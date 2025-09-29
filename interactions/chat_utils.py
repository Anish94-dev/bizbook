import base64
import hashlib
import secrets
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from django.conf import settings
import json


class ChatEncryption:
    """
    End-to-end encryption utilities for chat messages
    Uses RSA for key exchange and AES-GCM for message encryption
    """
    
    @staticmethod
    def generate_key_pair():
        """Generate RSA key pair for a user"""
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend()
        )
        public_key = private_key.public_key()
        
        # Serialize keys
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        public_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        
        return {
            'private_key': private_pem.decode('utf-8'),
            'public_key': public_pem.decode('utf-8')
        }
    
    @staticmethod
    def encrypt_private_key(private_key_pem, password):
        """Encrypt private key with user's password"""
        private_key = serialization.load_pem_private_key(
            private_key_pem.encode('utf-8'),
            password=None,
            backend=default_backend()
        )
        
        # Generate salt
        salt = secrets.token_bytes(16)
        
        # Derive key from password
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
            backend=default_backend()
        )
        key = kdf.derive(password.encode('utf-8'))
        
        # Encrypt private key
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.BestAvailableEncryption(key)
        )
        
        return {
            'encrypted_private_key': base64.b64encode(private_pem).decode('utf-8'),
            'salt': base64.b64encode(salt).decode('utf-8')
        }
    
    @staticmethod
    def decrypt_private_key(encrypted_private_key_b64, password, salt_b64):
        """Decrypt private key with user's password"""
        try:
            salt = base64.b64decode(salt_b64.encode('utf-8'))
            encrypted_private_key = base64.b64decode(encrypted_private_key_b64.encode('utf-8'))
            
            # Derive key from password
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
                backend=default_backend()
            )
            key = kdf.derive(password.encode('utf-8'))
            
            # Load and decrypt private key
            private_key = serialization.load_pem_private_key(
                encrypted_private_key,
                password=key,
                backend=default_backend()
            )
            
            return private_key
        except Exception:
            return None
    
    @staticmethod
    def generate_session_key():
        """Generate AES session key for message encryption"""
        return secrets.token_bytes(32)  # 256-bit key
    
    @staticmethod
    def encrypt_message(message_text, session_key=None):
        """
        Encrypt message using AES-GCM
        Returns encrypted content and content hash
        """
        if session_key is None:
            session_key = ChatEncryption.generate_session_key()
        
        # Generate random IV
        iv = secrets.token_bytes(12)  # 96-bit IV for GCM
        
        # Create cipher
        cipher = Cipher(
            algorithms.AES(session_key),
            modes.GCM(iv),
            backend=default_backend()
        )
        encryptor = cipher.encryptor()
        
        # Encrypt message
        message_bytes = message_text.encode('utf-8')
        ciphertext = encryptor.update(message_bytes) + encryptor.finalize()
        
        # Combine IV, ciphertext, and auth tag
        encrypted_data = iv + ciphertext + encryptor.tag
        encrypted_b64 = base64.b64encode(encrypted_data).decode('utf-8')
        
        # Generate content hash for integrity verification
        content_hash = hashlib.sha256(message_text.encode('utf-8')).hexdigest()
        
        return encrypted_b64, content_hash
    
    @staticmethod
    def decrypt_message(encrypted_b64, session_key):
        """
        Decrypt message using AES-GCM
        Returns decrypted message text
        """
        try:
            encrypted_data = base64.b64decode(encrypted_b64.encode('utf-8'))
            
            # Extract IV, ciphertext, and auth tag
            iv = encrypted_data[:12]
            ciphertext = encrypted_data[12:-16]
            tag = encrypted_data[-16:]
            
            # Create cipher
            cipher = Cipher(
                algorithms.AES(session_key),
                modes.GCM(iv, tag),
                backend=default_backend()
            )
            decryptor = cipher.decryptor()
            
            # Decrypt message
            decrypted_bytes = decryptor.update(ciphertext) + decryptor.finalize()
            return decrypted_bytes.decode('utf-8')
            
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Decryption error: {e}", exc_info=True)
            return None
    
    @staticmethod
    def encrypt_session_key(session_key, public_key_pem):
        """Encrypt session key with recipient's public key"""
        public_key = serialization.load_pem_public_key(
            public_key_pem.encode('utf-8'),
            backend=default_backend()
        )
        
        encrypted_session_key = public_key.encrypt(
            session_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        
        return base64.b64encode(encrypted_session_key).decode('utf-8')
    
    @staticmethod
    def decrypt_session_key(encrypted_session_key_b64, private_key):
        """Decrypt session key with user's private key"""
        try:
            encrypted_session_key = base64.b64decode(encrypted_session_key_b64.encode('utf-8'))
            
            session_key = private_key.decrypt(
                encrypted_session_key,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
            
            return session_key
        except Exception:
            return None
    
    @staticmethod
    def verify_message_integrity(message_text, content_hash):
        """Verify message integrity using content hash"""
        calculated_hash = hashlib.sha256(message_text.encode('utf-8')).hexdigest()
        return calculated_hash == content_hash


class KeyManager:
    """
    Manage encryption keys for users and conversations
    """
    
    @staticmethod
    def create_user_keys(user, password):
        """Create encryption keys for a new user"""
        from .chat_models import UserEncryptionKey
        
        # Generate key pair
        keys = ChatEncryption.generate_key_pair()
        
        # Encrypt private key with password
        encrypted_private = ChatEncryption.encrypt_private_key(
            keys['private_key'], 
            password
        )
        
        # Save to database
        user_key, created = UserEncryptionKey.objects.get_or_create(
            user=user,
            defaults={
                'public_key': keys['public_key'],
                'private_key_encrypted': json.dumps(encrypted_private)
            }
        )
        
        return user_key
    
    @staticmethod
    def get_user_private_key(user, password):
        """Get user's decrypted private key"""
        try:
            user_key = user.encryption_key
            encrypted_data = json.loads(user_key.private_key_encrypted)
            
            private_key = ChatEncryption.decrypt_private_key(
                encrypted_data['encrypted_private_key'],
                password,
                encrypted_data['salt']
            )
            
            return private_key
        except Exception:
            return None
    
    @staticmethod
    def get_user_public_key(user):
        """Get user's public key"""
        try:
            return user.encryption_key.public_key
        except AttributeError:
            # User doesn't have encryption key
            return None
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error getting user public key: {e}")
            return None
    
    @staticmethod
    def rotate_user_keys(user, old_password, new_password):
        """Rotate user's encryption keys"""
        try:
            # Get current private key
            private_key = KeyManager.get_user_private_key(user, old_password)
            if not private_key:
                return False
            
            # Generate new key pair
            new_keys = ChatEncryption.generate_key_pair()
            
            # Encrypt new private key with new password
            encrypted_private = ChatEncryption.encrypt_private_key(
                new_keys['private_key'],
                new_password
            )
            
            # Update database
            user_key = user.encryption_key
            user_key.public_key = new_keys['public_key']
            user_key.private_key_encrypted = json.dumps(encrypted_private)
            user_key.key_version += 1
            user_key.save()
            
            return True
        except Exception:
            return False


class MessageProcessor:
    """
    Process messages for encryption/decryption and delivery
    """
    
    @staticmethod
    def prepare_message_for_sending(sender, recipients, message_content):
        """
        Prepare message for sending with end-to-end encryption
        Returns encrypted message data for each recipient
        """
        # Generate session key for this message
        session_key = ChatEncryption.generate_session_key()
        
        # Encrypt message content
        encrypted_content, content_hash = ChatEncryption.encrypt_message(
            message_content, 
            session_key
        )
        
        # Prepare encrypted session keys for each recipient
        recipient_keys = {}
        for recipient in recipients:
            public_key = KeyManager.get_user_public_key(recipient)
            if public_key:
                encrypted_session_key = ChatEncryption.encrypt_session_key(
                    session_key, 
                    public_key
                )
                recipient_keys[str(recipient.id)] = encrypted_session_key
        
        return {
            'encrypted_content': encrypted_content,
            'content_hash': content_hash,
            'recipient_keys': recipient_keys
        }
    
    @staticmethod
    def decrypt_message_for_user(user, password, encrypted_content, encrypted_session_key):
        """
        Decrypt message for a specific user
        Returns decrypted message content
        """
        try:
            # Get user's private key
            private_key = KeyManager.get_user_private_key(user, password)
            if not private_key:
                return None
            
            # Decrypt session key
            session_key = ChatEncryption.decrypt_session_key(
                encrypted_session_key, 
                private_key
            )
            if not session_key:
                return None
            
            # Decrypt message content
            decrypted_content = ChatEncryption.decrypt_message(
                encrypted_content, 
                session_key
            )
            
            return decrypted_content
        except Exception:
            return None


class SecurityUtils:
    """
    Additional security utilities for the chat system
    """
    
    @staticmethod
    def generate_device_fingerprint(request):
        """Generate device fingerprint for security"""
        import hashlib
        
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        ip_address = SecurityUtils.get_client_ip(request)
        accept_language = request.META.get('HTTP_ACCEPT_LANGUAGE', '')
        
        fingerprint_data = f"{user_agent}{ip_address}{accept_language}"
        return hashlib.sha256(fingerprint_data.encode('utf-8')).hexdigest()
    
    @staticmethod
    def get_client_ip(request):
        """Get client IP address"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    @staticmethod
    def is_rate_limited(user_id, action_type, max_requests=100, window_minutes=60):
        """Check if user is rate limited for specific action"""
        from django.core.cache import cache
        
        cache_key = f"rate_limit:{user_id}:{action_type}"
        current_requests = cache.get(cache_key, 0)
        
        if current_requests >= max_requests:
            return True
        
        # Increment counter
        cache.set(cache_key, current_requests + 1, window_minutes * 60)
        return False
    
    @staticmethod
    def log_security_event(user, event_type, details, request=None):
        """Log security events for monitoring"""
        import logging
        
        logger = logging.getLogger('security')
        
        event_data = {
            'user_id': user.id if user else None,
            'username': user.username if user else None,
            'event_type': event_type,
            'details': details,
            'timestamp': timezone.now().isoformat(),
        }
        
        if request:
            event_data.update({
                'ip_address': SecurityUtils.get_client_ip(request),
                'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                'device_fingerprint': SecurityUtils.generate_device_fingerprint(request)
            })
        
        logger.info(f"Security Event: {json.dumps(event_data)}")
