def require_role(request, allowed_roles):
    user_role = request.session.get("role")
    return user_role in allowed_roles 