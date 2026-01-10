"""
Email validation rules: regex, spam traps, role-based, temporary domains
"""
import re
import pandas as pd
from logging_config import get_logger

logger = get_logger('rules')


class ValidationRules:
    """Collection of email validation rules"""
    
    def __init__(self):
        self.temp_domains = {
            'mailinator.com', 'tempmail.com', '10minutemail.com',
            'guerrillamail.com', 'trashmail.com', 'dispostable.com',
            'maildrop.cc', 'getnada.com', 'yopmail.com', 'temp-mail.org',
            'mailnesia.com', 'throwawaymail.com', 'fakeinbox.com',
            'mailinator.net', 'byom.de', 'tmpmail.net', 'discard.email',
            'sharklasers.com', 'guerrillamail.info', 'grr.la', 'guerrillamail.biz',
            'guerrillamail.de', 'guerrillamail.net', 'guerrillamail.org',
            'guerrillamailblock.com', 'pokemail.net', 'spam4.me'
        }
        
        self.dead_domains = {
            'aim.com', 'compuserve.com', 'netscape.net', 'excite.com',
            'earthlink.net', 'juno.com', 'altavista.com', 'icq.com',
            'myspace.com', 'friendster.com', 'hi5.com'
        }
        
        self.spam_trap_patterns = {
            'spam', 'nobody', 'invalid', 'test', 'webmaster',
            'postmaster', 'abuse', 'hello', 'feedback', 'news',
            'media', 'no-reply', 'donotreply', 'noreply', 'null',
            'trash', 'delete', 'remove', 'unsubscribe', 'optout',
            'honeypot', 'spamtrap'
        }
        
        self.blacklisted_domains = {
            'vsnl.com', 'mtnl.net.in', 'vsnl.in', 'vnsl.net',
            'eth.net', 'airtel.com', 'airtel.in', 'airtelworld.com',
            'satyam.net.in', 'rediffmail.com', 'dataone.com',
            'airtelbroadband.in', 'bom7.vsnl.net.in', 'rediffmailpro.com',
            'mantraonline.com', 'sify.com', 'hathway.net', 'dishnetdsl.net'
        }
        
        self.role_prefixes = {
            'info', 'sales', 'support', 'admin', 'manage', 'contact',
            'help', 'service', 'team', 'office', 'marketing', 'noreply',
            'mail', 'helpdesk', 'billing', 'accounts', 'enquiry',
            'inquiry', 'orders', 'customerservice', 'careers', 'hr'
        }
        
        # Compiled regex for better performance
        self.email_pattern = re.compile(
            r'^[a-zA-Z0-9][a-zA-Z0-9._%+-]{0,63}@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        )
    
    def is_valid_structure(self, email):
        """Check if email matches valid structure pattern"""
        if not email or not isinstance(email, str):
            return False
        
        email = email.strip()
        
        # Basic length checks
        if len(email) > 254 or len(email) < 5:
            return False
        
        # Check for @ symbol
        if email.count('@') != 1:
            return False
        
        local, domain = email.rsplit('@', 1)
        
        # Local part checks
        if not local or len(local) > 64:
            return False
        
        # Domain checks
        if not domain or len(domain) > 253:
            return False
        
        # Check with regex
        if not self.email_pattern.match(email):
            return False
        
        # Additional checks
        if '..' in email or email.startswith('.') or email.endswith('.'):
            return False
        
        return True
    
    def is_temp_domain(self, domain):
        """Check if domain is a temporary email provider"""
        return domain.lower() in self.temp_domains
    
    def is_dead_domain(self, domain):
        """Check if domain is known to be defunct"""
        return domain.lower() in self.dead_domains
    
    def is_blacklisted(self, domain):
        """Check if domain is blacklisted"""
        return domain.lower() in self.blacklisted_domains
    
    def is_spam_trap(self, email):
        """Check if email matches spam trap patterns"""
        local_part = email.split('@')[0].lower()
        
        # Check exact matches
        for pattern in self.spam_trap_patterns:
            if pattern in local_part:
                return True
        
        return False
    
    def is_role_based(self, email):
        """Check if email is role-based (not personal)"""
        local_part = email.split('@')[0].lower()
        
        # Split by common separators
        parts = re.split(r'[\.\-_]', local_part)
        
        if not parts:
            return False
        
        # Check if first part matches role prefix
        return parts[0] in self.role_prefixes
    
    def validate_basic(self, email):
        """
        Run all basic validation rules
        Returns: (is_valid, reason)
        """
        # Handle empty/null values
        if pd.isna(email) or not isinstance(email, str):
            return False, "Empty or invalid type"
        
        email = email.strip()
        
        # Structure validation
        if not self.is_valid_structure(email):
            logger.debug(f"Invalid structure: {email}")
            return False, "Invalid structure"
        
        # Extract domain
        try:
            domain = email.split('@')[1].lower()
        except IndexError:
            return False, "Invalid format"
        
        # Dead domain check
        if self.is_dead_domain(domain):
            logger.debug(f"Dead domain: {domain}")
            return False, "Dead domain"
        
        # Temporary domain check
        if self.is_temp_domain(domain):
            logger.debug(f"Temporary domain: {domain}")
            return False, "Temporary email"
        
        # Spam trap check
        if self.is_spam_trap(email):
            logger.debug(f"Spam trap: {email}")
            return False, "Spam trap"
        
        # Role-based check
        if self.is_role_based(email):
            logger.debug(f"Role-based: {email}")
            return False, "Role-based email"
        
        # Blacklist check
        if self.is_blacklisted(domain):
            logger.debug(f"Blacklisted: {domain}")
            return False, "Blacklisted domain"
        
        return True, "Passed basic checks"