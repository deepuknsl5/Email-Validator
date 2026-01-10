"""
Flask web application for email validation
"""
from flask import Flask, render_template, request, send_from_directory, jsonify
import os
import uuid
import threading
from config import get_config
from logging_config import setup_logging, get_logger
from workers import TaskManager, ValidationWorker

# Initialize logging
setup_logging()
logger = get_logger('webapp')

# Initialize Flask app
app = Flask(__name__, template_folder='templates')
config = get_config()
app.config.from_object(config)

# Create required folders
os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(config.OUTPUT_FOLDER, exist_ok=True)

# Initialize task manager and worker
task_manager = TaskManager()
worker = ValidationWorker()


def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in config.ALLOWED_EXTENSIONS


@app.route('/', methods=['GET'])
def index():
    """Render upload page"""
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle file upload and start validation"""
    try:
        # Check if file is present
        if 'file' not in request.files:
            logger.warning("No file in request")
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        # Check if filename is empty
        if file.filename == '':
            logger.warning("Empty filename")
            return jsonify({'error': 'No file selected'}), 400
        
        # Check if file type is allowed
        if not allowed_file(file.filename):
            logger.warning(f"Invalid file type: {file.filename}")
            return jsonify({
                'error': f'Invalid file type. Allowed: {", ".join(config.ALLOWED_EXTENSIONS)}'
            }), 400
        
        # Save uploaded file
        filename = file.filename
        filepath = os.path.join(config.UPLOAD_FOLDER, filename)
        file.save(filepath)
        logger.info(f"File uploaded: {filename}")
        
        # Create task
        task_id = str(uuid.uuid4())
        task = task_manager.create_task(task_id, filename)
        
        # Start validation in background thread
        thread = threading.Thread(
            target=worker.validate_file,
            args=(task, filepath)
        )
        thread.daemon = True
        thread.start()
        
        logger.info(f"Started validation task: {task_id}")
        
        return jsonify({
            'success': True,
            'task_id': task_id,
            'message': 'Validation started'
        })
        
    except Exception as e:
        logger.error(f"Upload error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/progress/<task_id>', methods=['GET'])
def get_progress(task_id):
    """Get validation progress"""
    task = task_manager.get_task(task_id)
    
    if not task:
        return jsonify({'error': 'Task not found'}), 404
    
    return jsonify(task.to_dict())

@app.route('/progress', methods=['GET'])
def get_progress_query():
    """Get validation progress via query parameter"""
    task_id = request.args.get('task_id')
    
    if not task_id:
        return jsonify({'error': 'No task_id provided'}), 400
    
    task = task_manager.get_task(task_id)
    
    if not task:
        return jsonify({'error': 'Task not found'}), 404
    
    return jsonify(task.to_dict())


@app.route('/download/<filename>', methods=['GET'])
def download_file(filename):
    """Download result file"""
    try:
        return send_from_directory(
            config.OUTPUT_FOLDER,
            filename,
            as_attachment=True
        )
    except FileNotFoundError:
        logger.error(f"File not found: {filename}")
        return jsonify({'error': 'File not found'}), 404


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'email-validator',
        'max_workers': config.MAX_WORKERS
    })


@app.errorhandler(413)
def request_entity_too_large(error):
    """Handle file too large error"""
    return jsonify({
        'error': f'File too large. Maximum size: {config.MAX_CONTENT_LENGTH // (1024*1024)}MB'
    }), 413


@app.errorhandler(500)
def internal_server_error(error):
    """Handle internal server error"""
    logger.error(f"Internal server error: {str(error)}", exc_info=True)
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    logger.info("Starting Email Validator Web Application")
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=config.DEBUG
    )