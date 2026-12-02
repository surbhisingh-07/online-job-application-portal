from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.employer import employer_bp
from routes.public import public_bp
from routes.seeker import seeker_bp

__all__ = ["public_bp", "auth_bp", "seeker_bp", "employer_bp", "admin_bp"]
