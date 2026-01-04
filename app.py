from flask import Flask, render_template, request, send_from_directory, jsonify
import os, threading, uuid
import pandas as pd
from datetime import datetime
from main_validation import EmailValidator
import re 
 
 
app = Flask(__name__, template_folder='templates')
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
ALLOWED_EXTENSIONS = {'csv', 'xlsx'}
 
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)
 
tasks = {}  # task_id -> progress info
 
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS
 
def run_validation(task_id, filepath, filename):
    task=tasks[task_id]
    df = pd.read_csv(filepath) if filename.lower().endswith('.csv') else pd.read_excel(filepath)
    # df = pd.read_csv(filepath) if filename.lower().endswith('.csv') else pd.read_excel(filepath, engine="xlrd")
 
    df.columns = df.columns.str.strip()
    possible_email_cols = ['Email', 'Email ID', 'EMAIL_ID', 'EmailId', 'Email Address', 'E-mail', 'email','EMAIL', 'Email Contact', 'technical_email','[Email]']
    email_col = None
 
    for col in df.columns:
        if col.strip().lower() in [name.lower() for name in possible_email_cols]:
            email_col = col
            break
    if not email_col:
        raise ValueError("Input file must contain a column with email addresses (e.g., 'Email', 'Email ID', etc.).")
 
    total=len(df)
    task['total']=total
    validator=EmailValidator()
    results=[]
    for i,email in enumerate(df[email_col]):
        results.append(validator.validate(email))
        task['current']=i+1
 
    df['is_valid']=results
 
    base=os.path.splitext(filename)[0]
    detailed_name = f"{base}_validated.csv"
    summary_name = f"{base}_summary.xlsx"
 
    df.to_csv(os.path.join(OUTPUT_FOLDER, detailed_name), index=False)
 
 
    summary={
        'Date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'Filename': filename,
        'Total': total,
        'Valid': results.count('Valid'),
        'Invalid': results.count('Invalid'),
        'Likely Valid': results.count('Likely Valid')
    }
 
    pd.DataFrame([summary]).to_excel(os.path.join(OUTPUT_FOLDER, summary_name), index=False)
    # Update task with output files
    task['files'] = {
        'Validated File': detailed_name,
        'Summary Excel': summary_name
    }
    task['status'] = 'done'
 
@app.route('/', methods=['GET','POST'])
def upload_file():
    if request.method=='POST':
        file=request.files.get('file')
        if file and allowed_file(file.filename):
            filename=file.filename
            path=os.path.join(UPLOAD_FOLDER,filename)
            file.save(path)
            task_id=str(uuid.uuid4())
            tasks[task_id]={'total':1,'current':0,'status':'processing','files':{}}
            threading.Thread(target=run_validation,args=(task_id,path,filename)).start()
            return render_template('progress.html',task_id=task_id)
        return "Invalid file."
    return render_template('index.html')
 
@app.route('/progress/<task_id>')
def progress(task_id):
    return jsonify(tasks.get(task_id,{'error':'invalid id'}))
 
@app.route('/download_file/<fname>')
def download(fname):
    return send_from_directory(OUTPUT_FOLDER,fname,as_attachment=True)
 
if __name__=='__main__':
    app.run(debug=False)