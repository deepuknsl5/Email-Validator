"""
Main email validation engine - orchestrates validation pipeline
"""
from validator.rules import ValidationRules
from validator.dns import DNSResolver
from validator.smtp import SMTPValidator
from logging_config import get_logger

logger = get_logger('engine')


class EmailValidationEngine:
    """
    Main validation engine that coordinates all validation steps
    """
    
    def __init__(self):
        self.rules = ValidationRules()
        self.dns = DNSResolver()
        self.smtp = SMTPValidator()
        self.validation_count = 0
    
    def validate(self, email):
        """
        Run complete validation pipeline
        
        Returns: dict with keys:
            - status: 'Valid', 'Invalid', or 'Likely Valid'
            - reason: str explaining the result
            - checks: dict of individual check results
        """
        self.validation_count += 1
        
        result = {
            'status': 'Invalid',
            'reason': 'Unknown',
            'checks': {}
        }
        
        # Step 1: Basic rules validation
        is_valid, reason = self.rules.validate_basic(email)
        result['checks']['basic_rules'] = {'passed': is_valid, 'reason': reason}
        
        if not is_valid:
            result['status'] = 'Invalid'
            result['reason'] = reason
            logger.debug(f"Email failed basic rules: {email} - {reason}")
            return result
        
        # Extract domain for DNS/SMTP checks
        try:
            domain = email.split('@')[1].lower()
        except IndexError:
            result['status'] = 'Invalid'
            result['reason'] = 'Invalid format'
            return result
        
        # Step 2: DNS domain existence check
        domain_exists = self.dns.domain_exists(domain)
        result['checks']['domain_exists'] = {'passed': domain_exists}
        
        if not domain_exists:
            result['status'] = 'Invalid'
            result['reason'] = 'Domain does not exist'
            logger.debug(f"Domain does not exist: {domain}")
            return result
        
        # Step 3: MX records check
        mx_records = self.dns.get_mx_records(domain)
        result['checks']['mx_records'] = {
            'passed': len(mx_records) > 0,
            'count': len(mx_records)
        }
        
        if not mx_records:
            result['status'] = 'Invalid'
            result['reason'] = 'No MX records found'
            logger.debug(f"No MX records for domain: {domain}")
            return result
        
        # Step 4: SMTP validation
        smtp_success, smtp_status = self.smtp.validate(email, mx_records)
        result['checks']['smtp'] = {
            'passed': smtp_success,
            'status': smtp_status
        }
        
        result['status'] = smtp_status
        result['reason'] = f"SMTP validation: {smtp_status}"
        
        logger.info(f"Validation complete for {email}: {smtp_status}")
        return result
    
    def validate_simple(self, email):
        """
        Simplified validation that returns just the status string
        For backward compatibility with existing code
        
        Returns: 'Valid', 'Invalid', or 'Likely Valid'
        """
        result = self.validate(email)
        return result['status']
    
    def get_stats(self):
        """Get validation statistics"""
        return {
            'total_validations': self.validation_count,
            'cache_stats': self.dns.get_cache_stats()
        }
    
    def clear_cache(self):
        """Clear DNS cache"""
        self.dns.clear_cache()