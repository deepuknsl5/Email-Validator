"""
Parallel email validation workers and task tracking
"""
import pandas as pd
import os
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from validator.engine import EmailValidationEngine
from logging_config import get_logger
from config import get_config

logger = get_logger('workers')
config = get_config()


class ValidationTask:
    """Track progress and results of a validation task"""
    
    def __init__(self, task_id, filename):
        self.task_id = task_id
        self.filename = filename
        self.status = 'processing'  # processing, done, error
        self.total = 0
        self.current = 0
        self.error = None
        self.files = {}
        self.start_time = datetime.now()
        self.end_time = None
        self.summary = {}
    
    def to_dict(self):
        """Convert to dictionary for JSON response"""
        data = {
            'task_id': self.task_id,
            'filename': self.filename,
            'status': self.status,
            'total': self.total,
            'current': self.current,
            'files': self.files,
            'summary': self.summary
        }
        
        if self.error:
            data['error'] = self.error
        
        if self.status == 'processing' and self.total > 0:
            data['percentage'] = round((self.current / self.total) * 100, 1)
        
        if self.end_time:
            duration = (self.end_time - self.start_time).total_seconds()
            data['duration'] = round(duration, 2)
        
        return data


class TaskManager:
    """Manage validation tasks"""
    
    def __init__(self):
        self.tasks = {}
    
    def create_task(self, task_id, filename):
        """Create new validation task"""
        task = ValidationTask(task_id, filename)
        self.tasks[task_id] = task
        logger.info(f"Created task {task_id} for file {filename}")
        return task
    
    def get_task(self, task_id):
        """Get task by ID"""
        return self.tasks.get(task_id)
    
    def remove_task(self, task_id):
        """Remove completed task"""
        if task_id in self.tasks:
            del self.tasks[task_id]
            logger.info(f"Removed task {task_id}")


class ValidationWorker:
    """Handle parallel email validation"""
    
    def __init__(self, max_workers=None):
        self.max_workers = max_workers or config.MAX_WORKERS
        logger.info(f"Initialized ValidationWorker with {self.max_workers} workers")
    
    def validate_file(self, task, filepath):
        """
        Validate all emails in a file using parallel processing
        
        Args:
            task: ValidationTask instance
            filepath: path to input file
        """
        try:
            # Read file
            df = self._read_file(filepath, task.filename)
            if df is None:
                return
            
            # Find email column
            email_col = self._find_email_column(df, task)
            if not email_col:
                return
            
            # Set up task
            task.total = len(df)
            logger.info(f"Starting validation of {task.total} emails")
            
            # Validate in parallel
            results = self._validate_parallel(df[email_col], task)
            
            # Add results to dataframe
            df['is_valid'] = results
            
            # Save output files
            self._save_outputs(df, task, results)
            
            # Mark as done
            task.status = 'done'
            task.end_time = datetime.now()
            logger.info(f"Task {task.task_id} completed successfully")
            
        except Exception as e:
            logger.error(f"Task {task.task_id} failed: {str(e)}", exc_info=True)
            task.status = 'error'
            task.error = str(e)
            task.end_time = datetime.now()
    
    def _read_file(self, filepath, filename):
        """Read CSV or Excel file"""
        try:
            if filename.lower().endswith('.csv'):
                df = pd.read_csv(filepath)
            elif filename.lower().endswith(('.xlsx', '.xls')):
                df = pd.read_excel(filepath)
            else:
                raise ValueError(f"Unsupported file format: {filename}")
            
            # Clean column names
            df.columns = df.columns.str.strip()
            
            logger.info(f"Read file with {len(df)} rows and {len(df.columns)} columns")
            return df
            
        except Exception as e:
            logger.error(f"Error reading file {filename}: {str(e)}")
            raise
    
    def _find_email_column(self, df, task):
        """Find the email column in dataframe"""
        possible_names = [
            'Email', 'Email ID', 'EMAIL_ID', 'EmailId', 'Email Address',
            'E-mail', 'email', 'EMAIL', 'Email Contact', 'technical_email',
            '[Email]', 'email_address', 'EmailAddress', 'E-Mail', 'e-mail'
        ]
        
        # Try exact match first
        for col in df.columns:
            if col in possible_names:
                logger.info(f"Found email column: {col}")
                return col
        
        # Try case-insensitive match
        lower_cols = {col.lower(): col for col in df.columns}
        for name in possible_names:
            if name.lower() in lower_cols:
                found_col = lower_cols[name.lower()]
                logger.info(f"Found email column (case-insensitive): {found_col}")
                return found_col
        
        # Column not found
        error_msg = (
            f"No email column found. Available columns: {', '.join(df.columns)}. "
            f"Expected one of: {', '.join(possible_names[:5])}..."
        )
        logger.error(error_msg)
        task.status = 'error'
        task.error = error_msg
        return None
    
    def _validate_parallel(self, emails, task):
        """Validate emails in parallel"""
        total = len(emails)
        results = [None] * total
        
        # Create validator instances for each worker
        validators = [EmailValidationEngine() for _ in range(self.max_workers)]
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all validation tasks
            future_to_index = {}
            
            for i, email in enumerate(emails):
                validator = validators[i % self.max_workers]
                future = executor.submit(self._validate_single, email, validator)
                future_to_index[future] = i
            
            # Collect results as they complete
            for future in as_completed(future_to_index):
                idx = future_to_index[future]
                
                try:
                    result = future.result()
                    results[idx] = result
                    
                except Exception as e:
                    logger.error(f"Validation error at index {idx}: {str(e)}")
                    results[idx] = 'Error'
                
                # Update progress
                task.current = sum(1 for r in results if r is not None)
                
                # Log progress every 10%
                if task.current % max(1, total // 10) == 0:
                    logger.info(f"Progress: {task.current}/{total} ({task.current*100//total}%)")
        
        return results
    
    def _validate_single(self, email, validator):
        """Validate a single email"""
        try:
            return validator.validate_simple(email)
        except Exception as e:
            logger.error(f"Error validating {email}: {str(e)}")
            return 'Error'
    
    def _save_outputs(self, df, task, results):
        """Save validation results to files"""
        base_name = os.path.splitext(task.filename)[0]
        
        # Save validated file
        validated_name = f"{base_name}_validated.csv"
        validated_path = os.path.join(config.OUTPUT_FOLDER, validated_name)
        df.to_csv(validated_path, index=False)
        logger.info(f"Saved validated file: {validated_name}")
        
        # Calculate summary
        valid_count = results.count('Valid')
        invalid_count = results.count('Invalid')
        likely_valid_count = results.count('Likely Valid')
        error_count = results.count('Error')
        
        # Create summary
        task.summary = {
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'filename': task.filename,
            'total': task.total,
            'valid': valid_count,
            'invalid': invalid_count,
            'likely_valid': likely_valid_count,
            'errors': error_count,
            'valid_percentage': round((valid_count / task.total) * 100, 2) if task.total > 0 else 0
        }
        
        # Save summary as Excel
        summary_name = f"{base_name}_summary.xlsx"
        summary_path = os.path.join(config.OUTPUT_FOLDER, summary_name)
        pd.DataFrame([task.summary]).to_excel(summary_path, index=False)
        logger.info(f"Saved summary file: {summary_name}")
        
        # Update task files
        task.files = {
            'Validated File': validated_name,
            'Summary Report': summary_name
        }
        
        logger.info(
            f"Validation complete - Valid: {valid_count}, "
            f"Invalid: {invalid_count}, Likely Valid: {likely_valid_count}, "
            f"Errors: {error_count}"
        )