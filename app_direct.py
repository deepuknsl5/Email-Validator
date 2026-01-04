
from flask import Flask, render_template, request, send_from_directory, jsonify
import os, threading, uuid
import pandas as pd
from datetime import datetime
from main_validation import EmailValidator
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
 
 
app = Flask(__name__, template_folder='templates')
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs1'
ALLOWED_EXTENSIONS = {'csv', 'xlsx'}
 
# Number of parallel workers for email validation
MAX_WORKERS = 8
 
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)
 
tasks = {}  # task_id -> progress info
 
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS
 
def validate_single_email(email, index, validator):
    """Validate a single email and return result with index"""
    return {
        'index': index,
        'result': validator.validate(email)
    }
 
def run_validation(task_id, filepath, filename):
    task = tasks[task_id]
 
    try:
        # Read file
        df = pd.read_csv(filepath) if filename.lower().endswith('.csv') else pd.read_excel(filepath)
        df.columns = df.columns.str.strip()
 
        # Find email column
        possible_email_cols = ['Email', 'Email ID', 'EMAIL_ID', 'EmailId', 'Email Address', 
                               'E-mail', 'email', 'EMAIL', 'Email Contact', 'technical_email', '[Email]']
        email_col = None
 
        for col in df.columns:
            if col.strip().lower() in [name.lower() for name in possible_email_cols]:
                email_col = col
                break
 
        if not email_col:
            task['status'] = 'error'
            task['error'] = "Input file must contain a column with email addresses"
            return
 
        total = len(df)
        task['total'] = total
 
        # Pre-allocate results list
        results = [None] * total
 
        # Process all emails in parallel
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            # Create validator instances for workers
            validators = [EmailValidator() for _ in range(MAX_WORKERS)]
 
            # Submit all validation tasks
            future_to_index = {}
            for i, email in enumerate(df[email_col]):
                validator = validators[i % MAX_WORKERS]
                future = executor.submit(validate_single_email, email, i, validator)
                future_to_index[future] = i
 
            # Collect results as they complete
            for future in as_completed(future_to_index):
                try:
                    result_data = future.result()
                    results[result_data['index']] = result_data['result']
                    task['current'] = sum(1 for r in results if r is not None)
 
                except Exception as e:
                    idx = future_to_index[future]
                    results[idx] = 'Error'
                    task['current'] = sum(1 for r in results if r is not None)
 
        # Add results to dataframe
        df['is_valid'] = results
 
        # Save outputs
        base = os.path.splitext(filename)[0]
        detailed_name = f"{base}_validated.csv"
        # valid_only_name = f"{base}_valid_only.csv"
        # summary_name = f"{base}_summary.xlsx"
 
        # Save all records with validation status
        df.to_csv(os.path.join(OUTPUT_FOLDER, detailed_name), index=False)
 
        # Save only valid records
        valid_df = df[df['is_valid'] == 'Valid']
        # valid_df.to_csv(os.path.join(OUTPUT_FOLDER, valid_only_name), index=False)
 
        # Create summary
        valid_count = results.count('Valid')
        invalid_count = results.count('Invalid')
        likely_valid_count = results.count('Likely Valid')
 
        summary = {
            'Date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'Filename': filename,
            'Total': total,
            'Valid': valid_count,
            'Invalid': invalid_count,
            'Likely Valid': likely_valid_count,
            'Processing Method': 'Parallel'
        }
 
        # pd.DataFrame([summary]).to_excel(os.path.join(OUTPUT_FOLDER, summary_name), index=False)
 
        # Update task with output files
        task['files'] = {
            'All Records (Validated)': detailed_name,
            # 'Valid Records Only': valid_only_name,
            # 'Summary Excel': summary_name
        }
        task['status'] = 'done'
 
    except Exception as e:
        task['status'] = 'error'
        task['error'] = str(e)
 
@app.route('/', methods=['GET','POST'])
def upload_file():
    if request.method == 'POST':
        file = request.files.get('file')
        if file and allowed_file(file.filename):
            filename = file.filename
            path = os.path.join(UPLOAD_FOLDER, filename)
            file.save(path)
            task_id = str(uuid.uuid4())
            tasks[task_id] = {
                'total': 1,
                'current': 0,
                'status': 'processing',
                'files': {}
            }
            threading.Thread(target=run_validation, args=(task_id, path, filename)).start()
            return render_template('progress.html', task_id=task_id)
        return "Invalid file."
    return render_template('index.html')
 
@app.route('/progress/<task_id>')
def progress(task_id):
    task_data = tasks.get(task_id, {'error': 'invalid id'})
    if 'error' not in task_data and task_data['status'] == 'processing':
        # Calculate percentage
        if task_data['total'] > 0:
            task_data['percentage'] = round((task_data['current'] / task_data['total']) * 100, 1)
    return jsonify(task_data)
 
@app.route('/download_file/<fname>')
def download(fname):
    return send_from_directory(OUTPUT_FOLDER, fname, as_attachment=True)
 
if __name__ == '__main__':
    app.run(debug=False)
 