"""
Custom permissions for the Coaching Management System.

Single-coach model: the admin/superuser IS the coach.
All "coach" checks are simplified to request.user.is_staff.
"""
from rest_framework import permissions


class IsCoachOrReadOnly(permissions.BasePermission):
    """
    Write access requires staff (the admin/coach). Read access for any authenticated user.
    """

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return request.user.is_authenticated
        return request.user.is_authenticated and request.user.is_staff

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_staff


class IsOwnerOrCoach(permissions.BasePermission):
    """
    Object-level: staff (the coach/admin) can access everything.
    Regular users can only access objects they own.
    """

    def has_permission(self, request, view):
        return request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        # The coach (staff/admin) can access everything
        if request.user.is_staff:
            return True

        # Trainee owns the object directly
        if hasattr(obj, 'user') and obj.user == request.user:
            return True

        # Trainee owns via membership
        if hasattr(obj, 'membership') and obj.membership.user == request.user:
            return True

        return False


class IsCoachOnly(permissions.BasePermission):
    """
    Only the coach (staff/admin) may access.
    """

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_staff


class IsOwnerOnly(permissions.BasePermission):
    """
    Only the owner of the object (or staff) may access.
    """

    def has_permission(self, request, view):
        return request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        if hasattr(obj, 'user'):
            return obj.user == request.user
        if hasattr(obj, 'author'):
            return obj.author == request.user
        if hasattr(obj, 'membership') and hasattr(obj.membership, 'user'):
            return obj.membership.user == request.user
        return False
