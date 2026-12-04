from django.shortcuts import redirect
from django.contrib import messages


class BuilderAccessRestrictionMiddleware:
    """
    Ensures builders logged into the Contractor Portal are strictly restricted
    to the /builder/ workspace and cannot access internal authority portals
    (such as /analytics/, /governance/, /manage/, or root authority views).
    Staff and superusers are exempt.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and not (request.user.is_staff or request.user.is_superuser):
            # Check if this user is a contractor/builder
            if hasattr(request.user, 'builder_profile'):
                path = request.path
                # Allowed paths for builder: /builder/, /static/, /media/
                if not (path.startswith('/builder/') or path.startswith('/static/') or path.startswith('/media/')):
                    messages.warning(request, "Access restricted: Contractor credentials are strictly scoped to the Builder Workspace.")
                    return redirect('builder:dashboard')

        return self.get_response(request)
