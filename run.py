"""
Email Validator Application Entry Point
"""
import os
import sys
from web.app import app
from logging_config import setup_logging, get_logger
from config import get_config

# Setup logging
setup_logging()
logger = get_logger('main')

def main():
    """Main application entry point"""
    try:
        # Get configuration
        env = os.environ.get('FLASK_ENV', 'development')
        config = get_config(env)
        
        logger.info("=" * 60)
        logger.info("Email Validator Application")
        logger.info("=" * 60)
        logger.info(f"Environment: {env}")
        logger.info(f"Debug Mode: {config.DEBUG}")
        logger.info(f"Max Workers: {config.MAX_WORKERS}")
        logger.info(f"Upload Folder: {config.UPLOAD_FOLDER}")
        logger.info(f"Output Folder: {config.OUTPUT_FOLDER}")
        logger.info("=" * 60)
        
        # Create required directories
        os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(config.OUTPUT_FOLDER, exist_ok=True)
        os.makedirs('logs', exist_ok=True)
        
        logger.info("Starting Flask application...")
        
        # Run application
        app.run(
            host='0.0.0.0',
            port=5000,
            debug=config.DEBUG,
            threaded=True
        )
        
    except KeyboardInterrupt:
        logger.info("Application stopped by user")
        sys.exit(0)
        
    except Exception as e:
        logger.error(f"Application failed to start: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()