"""
DNS and MX record resolution
"""
import dns.resolver
import dns.exception
from logging_config import get_logger
from config import get_config

logger = get_logger('dns')
config = get_config()


class DNSResolver:
    """Handle DNS and MX record lookups"""
    
    def __init__(self):
        self.resolver = dns.resolver.Resolver()
        self.resolver.timeout = config.DNS_TIMEOUT
        self.resolver.lifetime = config.DNS_LIFETIME
        
        # Use public DNS servers for reliability
        self.resolver.nameservers = ['8.8.8.8', '8.8.4.4', '1.1.1.1']
        
        # Cache for domain lookups
        self.domain_cache = {}
        self.cache_enabled = config.ENABLE_DOMAIN_CACHE
    
    def domain_exists(self, domain):
        """
        Check if domain exists using A and MX records
        Returns: bool
        """
        # Check cache first
        if self.cache_enabled and domain in self.domain_cache:
            return self.domain_cache[domain].get('exists', False)
        
        try:
            # Try A record first (faster)
            self.resolver.resolve(domain, 'A')
            logger.debug(f"Domain exists (A record): {domain}")
            
            if self.cache_enabled:
                if domain not in self.domain_cache:
                    self.domain_cache[domain] = {}
                self.domain_cache[domain]['exists'] = True
            
            return True
            
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            # Try MX record as fallback
            try:
                self.resolver.resolve(domain, 'MX')
                logger.debug(f"Domain exists (MX record): {domain}")
                
                if self.cache_enabled:
                    if domain not in self.domain_cache:
                        self.domain_cache[domain] = {}
                    self.domain_cache[domain]['exists'] = True
                
                return True
                
            except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
                logger.debug(f"Domain does not exist: {domain}")
                
                if self.cache_enabled:
                    if domain not in self.domain_cache:
                        self.domain_cache[domain] = {}
                    self.domain_cache[domain]['exists'] = False
                
                return False
                
        except (dns.exception.Timeout, dns.resolver.NoNameservers) as e:
            logger.warning(f"DNS timeout/error for {domain}: {str(e)}")
            return False
            
        except Exception as e:
            logger.error(f"Unexpected DNS error for {domain}: {str(e)}")
            return False
    
    def get_mx_records(self, domain):
        """
        Get MX records for domain
        Returns: list of dicts with 'preference' and 'exchange'
        """
        # Check cache first
        if self.cache_enabled and domain in self.domain_cache:
            cached_mx = self.domain_cache[domain].get('mx_records')
            if cached_mx is not None:
                return cached_mx
        
        try:
            mx_records = self.resolver.resolve(domain, 'MX')
            records = []
            
            for rdata in mx_records:
                exchange = str(rdata.exchange).rstrip('.')
                records.append({
                    'preference': rdata.preference,
                    'exchange': exchange
                })
            
            # Sort by preference (lower is higher priority)
            records.sort(key=lambda x: x['preference'])
            
            logger.debug(f"Found {len(records)} MX record(s) for {domain}")
            
            # Cache the result
            if self.cache_enabled:
                if domain not in self.domain_cache:
                    self.domain_cache[domain] = {}
                self.domain_cache[domain]['mx_records'] = records
            
            return records
            
        except dns.resolver.NXDOMAIN:
            logger.debug(f"No MX records - domain not found: {domain}")
            result = []
            
        except dns.resolver.NoAnswer:
            logger.debug(f"No MX records for domain: {domain}")
            result = []
            
        except dns.exception.Timeout:
            logger.warning(f"Timeout querying MX records for {domain}")
            result = []
            
        except dns.resolver.NoNameservers:
            logger.warning(f"No nameservers available for {domain}")
            result = []
            
        except Exception as e:
            logger.error(f"Unexpected error getting MX records for {domain}: {str(e)}")
            result = []
        
        # Cache empty result
        if self.cache_enabled:
            if domain not in self.domain_cache:
                self.domain_cache[domain] = {}
            self.domain_cache[domain]['mx_records'] = result
        
        return result
    
    def clear_cache(self):
        """Clear the domain cache"""
        self.domain_cache.clear()
        logger.info("DNS cache cleared")
    
    def get_cache_stats(self):
        """Get cache statistics"""
        return {
            'size': len(self.domain_cache),
            'enabled': self.cache_enabled
        }