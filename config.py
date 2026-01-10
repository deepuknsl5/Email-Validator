"""
Configuration settings for email validator
"""
import os

class Config:
    # Flask settings
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    DEBUG = False
    
    # Folder paths
    UPLOAD_FOLDER = 'uploads'
    OUTPUT_FOLDER = 'outputs'
    ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'xls'}
    
    # File size limits (16MB)
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    
    # Worker settings
    MAX_WORKERS = 8
    
    # DNS settings
    DNS_TIMEOUT = 10
    DNS_LIFETIME = 10
    DNS_RETRY_ATTEMPTS = 3
    
    # SMTP settings
    SMTP_TIMEOUT = 10
    SMTP_PORT = 25
    SMTP_DEBUG = False
    
    # Rate limiting
    VALIDATION_DELAY = 0.1  # seconds between validations
    
    # Cache settings
    ENABLE_DOMAIN_CACHE = True
    CACHE_SIZE = 1000
    
    # Logging
    LOG_LEVEL = 'INFO'
    LOG_FILE = 'email_validator.log'
    LOG_MAX_BYTES = 10 * 1024 * 1024  # 10MB
    LOG_BACKUP_COUNT = 5


class DevelopmentConfig(Config):
    DEBUG = True
    SMTP_DEBUG = True
    LOG_LEVEL = 'DEBUG'


class ProductionConfig(Config):
    DEBUG = False
    SMTP_DEBUG = False
    LOG_LEVEL = 'WARNING'


# Select configuration based on environment
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}

def get_config(env=None):
    """Get configuration based on environment"""
    if env is None:
        env = os.environ.get('FLASK_ENV', 'default')
    return config.get(env, config['default'])