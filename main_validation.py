import re
import pandas as pd
import socket
import smtplib
import dns.resolver
import time
import os
from datetime import datetime
 
class EmailValidator:
    def __init__(self):
        self.temp_domains = ['mailinator.com', 'tempmail.com', '10minutemail.com',
                            'guerrillamail.com', 'trashmail.com', 'dispostable.com',
                            'maildrop.cc', 'getnada.com', 'yopmail.com', 'temp-mail.org',
                            'mailnesia.com', 'throwawaymail.com', 'fakeinbox.com',
                            'mailinator.net', 'byom.de', 'tmpmail.net', 'discard.email']
        self.dead_domains = ['aim.com', 'compuserve.com', 'netscape.net', 'excite.com', 'earthlink.net', 'juno.com',
                            'altavista.com', 'icq.com', 'myspace.com', 'friendster.com', 'hi5.com']
        self.spam_traps = ['spam@example.com', 'nobody@example.com', 'invalid@example.com',
                          'test@example.com', 'webmaster@example.com', 'postmaster@example.com', 'abuse@example.com',
                          'hello@example.com', 'feedback@example.com', 'news@example.com', 'media@example.com',
                          'no-reply@example.com', 'donotreply@example.com', 'null@example.com', 'trash@example.com',
                          'delete@example.com', 'remove@example.com', 'unsubscribe@example.com', 'optout@example.com',
                          'honeypot@example.com', 'spamtrap@example.com']
        self.blacklist = ['vsnl.com', 'mtnl.net.in', 'vsnl.in', 'vnsl.net',
                         'eth.net', 'airtel.com', 'airtel.in', 'airtelworld.com',
                         'satyam.net.in', 'rediffmail.com', 'dataone.com', 'airtelbroadband.in',
                         'bom7.vsnl.net.in', 'rediffmailpro.com', '*.vsnl.net.in', 'mantraonline.com',
                         'sify.com', 'hathway.net', 'dishnetdsl.net']
        self.role_prefixes = ['info', 'sales', 'support', 'admin', 'manage',
                             'contact', 'help', 'service', 'team', 'office',
                             'marketing', 'noreply', 'mail', 'helpdesk']
        self.domain_cache = {}  # Cache for domain information
        # Configure DNS resolver with longer timeout and retries
        self.resolver = dns.resolver.Resolver()
        self.resolver.timeout = 10
        self.resolver.lifetime = 10
        self.resolver.retry_attempts = 3
 
    def is_valid_structure(self, email):
        pattern = r'^[a-zA-Z0-9][a-zA-Z0-9._%+-]{0,63}@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
 
    def domain_exists(self, domain):
        try:
            # Try both A and MX records to verify domain existence
            self.resolver.resolve(domain, 'A')
            return True
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            try:
                self.resolver.resolve(domain, 'MX')
                return True
            except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
                return False
        except (dns.exception.Timeout, dns.resolver.NoNameservers):
            return False
 
    def get_mx_records(self, domain):
        try:
            mx_records = self.resolver.resolve(domain, 'MX')
            records = []
            for rdata in mx_records:
                exchange = str(rdata.exchange).rstrip('.')
                records.append({
                    'preference': rdata.preference,
                    'exchange': exchange
                })
                print(f"Found MX record for {domain}: {rdata.preference} {exchange}")
            return records
        except dns.resolver.NXDOMAIN:
            print(f"No MX records found for domain: {domain}")
            return []
        except dns.resolver.NoAnswer:
            print(f"No answer when querying MX records for domain: {domain}")
            return []
        except dns.exception.Timeout:
            print(f"Timeout when querying MX records for domain: {domain}")
            return []
        except dns.resolver.NoNameservers:
            print(f"No nameservers found for domain: {domain}")
            return []
        except Exception as e:
            print(f"Unexpected error getting MX records for {domain}: {str(e)}")
            return []
 
    def is_temp_domain(self, domain):
        return domain.lower() in self.temp_domains
 
    def smtp_validation(self, email, mx_records):
        if not mx_records:
            return False, "Invalid"
 
        for record in mx_records:
            mx = record['exchange']
            try:
                print(f"Attempting SMTP connection to {mx}...")
                with smtplib.SMTP(mx, 25, timeout=10) as server:
                    server.set_debuglevel(1)  # Enable debug output
                    server.ehlo()
                    server.mail('verify@example.com')
                    code, msg = server.rcpt(email)
 
                    # Handle successful validation
                    if 200 <= code < 300:
                        print(f"SMTP validation successful for {email} via {mx}")
                        return True, "Valid"
 
                    # Handle temporary issues (greylisting, throttling, etc.)
                    elif 400 <= code < 500:
                        print(f"Temporary issue during SMTP validation for {email} via {mx}. Likely Valid.")
                        return False, "Likely Valid"
 
                    # Handle blocking due to blacklists (Spamhaus)
                    elif code == 550 and 'Spamhaus' in str(msg):
                        print(f"Blocked due to Spamhaus for {email} via {mx}. Marking as Likely Valid.")
                        return False, "Likely Valid"
 
            except smtplib.SMTPConnectError as e:
                print(f"Connection error to {mx}: {str(e)}")
                continue
            except smtplib.SMTPServerDisconnected as e:
                print(f"Server disconnected from {mx}: {str(e)}")
                continue
            except socket.timeout as e:
                print(f"Timeout connecting to {mx}: {str(e)}")
                continue
            except socket.gaierror as e:
                print(f"Address error for {mx}: {str(e)}")
                continue
            except ConnectionRefusedError as e:
                print(f"Connection refused by {mx}: {str(e)}")
                continue
            except Exception as e:
                print(f"Unexpected SMTP error with {mx}: {str(e)}")
                continue
 
        # If all attempts fail, mark as invalid
        return False, "Invalid"
 
 
    def is_spam_trap(self, email):
        return email.lower() in self.spam_traps
 
    def is_role_based(self, email):
        local_part = email.split('@')[0].lower()
        parts = re.split(r'[\.\-_]', local_part)
        return parts[0] in self.role_prefixes if parts else False
 
    def is_blacklisted(self, domain):
        return domain.lower() in self.blacklist
 
    def is_dead_domain(self, domain):
        return domain.lower() in self.dead_domains
 
    def validate(self, email):
        if pd.isna(email) or not isinstance(email, str):
            return "Invalid"
 
        # 1. Validate email structure- regex
        email = email.strip()
        if not self.is_valid_structure(email):
            print(f"Invalid email structure: {email}")
            return "Invalid"
 
        # Extract domain
        domain = email.split('@')[1].lower()
        print(f"\nValidating email: {email} (domain: {domain})")
 
        # 2. Check dead domain
        if self.is_dead_domain(domain):
            print(f"Domain is dead: {domain}")
            return "Invalid"
 
        # 3. Check domain existence
        if not self.domain_exists(domain):
            print(f"Domain does not exist: {domain}")
            return "Invalid"
 
        # 4. Check MX records
        if domain in self.domain_cache:
            mx_records = self.domain_cache[domain]['mx_records']
        else:
            mx_records = self.get_mx_records(domain)
            if not mx_records:
                print(f"No MX records found for domain: {domain}")
                return "Invalid"
            self.domain_cache[domain] = {
                'mx_records': mx_records
            }
 
        # 5. Temporary domain check
        if self.is_temp_domain(domain):
            print(f"Temporary email domain: {domain}")
            return "Invalid"
 
        # 6. Spam trap check
        if self.is_spam_trap(email):
            print(f"Spam trap email: {email}")
            return "Invalid"
 
        # 7. Role-based check
        if self.is_role_based(email):
            print(f"Role-based email: {email}")
            return "Invalid"
 
        # 8. Blacklist check
        if self.is_blacklisted(domain):
            print(f"Blacklisted domain: {domain}")
            return "Invalid"
 
        # 10. SMTP validation
        smtp_result, status = self.smtp_validation(email, mx_records)
        return status
 
 
 
def validate_emails(input_path, output_path):
 
    df = pd.read_csv(input_path)
    df.columns = df.columns.str.strip()
    if 'email' not in df.columns:
        print("Input file must contain an 'email' column.")
 
    validator = EmailValidator()
    results = []
 
    for i, email in enumerate(df['email']):
        is_valid = validator.validate(email)
        results.append(is_valid)
 
        # Throttle requests
        time.sleep(2)
 
    print("\nValidation Results:")
    df['is_valid'] = results
    df.to_csv(output_path, index=False)
    print(f"Valid emails: {results.count('Valid')}")
    print(f"Invalid emails: {results.count('Invalid')}")
    print(f"Likely valid emails: {results.count('Likely Valid')}")
 
 
if __name__ == "__main__":
    input_file = r"C:\Users\Dev14\Downloads\email_validator_web_complete (1)\coaching-centers-database(3666).csv"
    output_file = r"C:\Users\Dev13\Desktop\shubham_dev_13\valid_agarwal\validated_file\validated_file_coaching"
    validate_emails(input_file, output_file)