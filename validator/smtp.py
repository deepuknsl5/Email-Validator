"""
SMTP handshake validation
"""
import smtplib
import socket
from logging_config import get_logger
from config import get_config

logger = get_logger('smtp')
config = get_config()


class SMTPValidator:
    """Handle SMTP validation"""
    
    def __init__(self):
        self.timeout = config.SMTP_TIMEOUT
        self.port = config.SMTP_PORT
        self.debug = config.SMTP_DEBUG
    
    def validate(self, email, mx_records):
        """
        Validate email via SMTP handshake
        Returns: (success: bool, status: str)
        """
        if not mx_records:
            logger.debug(f"No MX records for email: {email}")
            return False, "Invalid"
        
        # Try each MX server in order of preference
        for record in mx_records:
            mx_host = record['exchange']
            
            try:
                result, status = self._check_smtp_server(email, mx_host)
                
                # If we get a definitive answer, return it
                if result or status in ["Valid", "Likely Valid"]:
                    return result, status
                
            except Exception as e:
                logger.debug(f"Error with MX {mx_host}: {str(e)}")
                continue
        
        # All MX servers failed or returned negative
        return False, "Invalid"
    
    def _check_smtp_server(self, email, mx_host):
        """
        Check single SMTP server
        Returns: (success: bool, status: str)
        """
        try:
            logger.debug(f"Connecting to SMTP server: {mx_host}")
            
            with smtplib.SMTP(mx_host, self.port, timeout=self.timeout) as server:
                if self.debug:
                    server.set_debuglevel(1)
                
                # EHLO/HELO
                server.ehlo()
                
                # MAIL FROM
                server.mail('verify@validator.example.com')
                
                # RCPT TO - this is where validation happens
                code, message = server.rcpt(email)
                
                logger.debug(f"SMTP response for {email}: {code} - {message}")
                
                # Interpret response codes
                return self._interpret_smtp_response(code, message, email, mx_host)
                
        except smtplib.SMTPConnectError as e:
            logger.debug(f"Connection error to {mx_host}: {str(e)}")
            return False, "Connection Error"
            
        except smtplib.SMTPServerDisconnected as e:
            logger.debug(f"Server disconnected {mx_host}: {str(e)}")
            return False, "Server Disconnected"
            
        except socket.timeout:
            logger.debug(f"Timeout connecting to {mx_host}")
            return False, "Timeout"
            
        except socket.gaierror as e:
            logger.debug(f"Address resolution error for {mx_host}: {str(e)}")
            return False, "DNS Error"
            
        except ConnectionRefusedError:
            logger.debug(f"Connection refused by {mx_host}")
            return False, "Connection Refused"
            
        except Exception as e:
            logger.warning(f"Unexpected SMTP error with {mx_host}: {str(e)}")
            return False, "SMTP Error"
    
    def _interpret_smtp_response(self, code, message, email, mx_host):
        """
        Interpret SMTP response codes
        Returns: (success: bool, status: str)
        """
        message_str = str(message).lower()
        
        # 2xx codes - Success
        if 200 <= code < 300:
            logger.info(f"Valid email confirmed: {email} via {mx_host}")
            return True, "Valid"
        
        # 4xx codes - Temporary failure (greylisting, rate limiting, etc.)
        elif 400 <= code < 500:
            logger.debug(f"Temporary issue for {email}: {code} - {message}")
            
            # Greylisting is common and doesn't mean invalid
            if 'greylist' in message_str or 'try again' in message_str:
                return False, "Likely Valid"
            
            # Rate limiting
            if 'rate limit' in message_str or 'throttl' in message_str:
                return False, "Likely Valid"
            
            # General temporary issue
            return False, "Likely Valid"
        
        # 5xx codes - Permanent failure
        elif 500 <= code < 600:
            # Check for specific rejection reasons
            
            # Blocked due to sender reputation (not the recipient's fault)
            if any(term in message_str for term in ['spamhaus', 'blacklist', 'blocked', 'rbl']):
                logger.debug(f"Sender blocked for {email}, marking as Likely Valid")
                return False, "Likely Valid"
            
            # Policy/filter rejections that may not indicate invalid email
            if any(term in message_str for term in ['policy', 'filter', 'security']):
                logger.debug(f"Policy rejection for {email}, marking as Likely Valid")
                return False, "Likely Valid"
            
            # Definite rejections
            if any(term in message_str for term in [
                'user unknown', 'does not exist', 'no such user',
                'invalid recipient', 'user not found', 'mailbox unavailable'
            ]):
                logger.debug(f"User not found: {email}")
                return False, "Invalid"
            
            # Mailbox full (valid email, just full)
            if 'mailbox full' in message_str or 'quota exceeded' in message_str:
                logger.debug(f"Mailbox full for {email}, marking as Likely Valid")
                return False, "Likely Valid"
            
            # Generic 5xx error
            logger.debug(f"Server error for {email}: {code} - {message}")
            return False, "Invalid"
        
        # Unknown response code
        else:
            logger.warning(f"Unexpected SMTP code {code} for {email}")
            return False, "Invalid"