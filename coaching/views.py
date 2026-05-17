"""
API Views — Single-Coach Edition
The admin/superuser IS the coach. All coach checks use request.user.is_staff.
"""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from memberships.models import Membership
from .models import (
    Coach, CoachAvailability, CoachingSession, SessionAttendance,
    SessionFeedback, EnhancedMembershipNote, NotificationLog
)
from .serializers import (
    CoachSerializer, CoachAvailabilitySerializer, CoachingSessionSerializer,
    CoachingSessionCreateSerializer, SessionAttendanceSerializer,
    SessionFeedbackSerializer, EnhancedMembershipNoteSerializer,
    NotificationLogSerializer, MembershipSerializer,
    ScheduleConflictSerializer, RescheduleSessionSerializer
)
from .permissions import IsCoachOrReadOnly, IsOwnerOrCoach, IsCoachOnly

User = get_user_model()


# ── Coach Profile ──────────────────────────────────────────────────────────────

class CoachProfileView(generics.RetrieveUpdateAPIView):
    """Get or update the single coach profile."""
    serializer_class = CoachSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        coach = Coach.get_solo()
        if coach is None:
            from rest_framework.exceptions import NotFound
            raise NotFound("Coach profile has not been created yet.")
        return coach

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated()]
        return [permissions.IsAuthenticated(), IsCoachOnly()]


# ── Availability ───────────────────────────────────────────────────────────────

class CoachAvailabilityListView(generics.ListCreateAPIView):
    """List and create availability slots."""
    serializer_class = CoachAvailabilitySerializer
    permission_classes = [permissions.IsAuthenticated, IsCoachOrReadOnly]

    def get_queryset(self):
        return CoachAvailability.objects.filter(is_active=True).order_by('day_of_week', 'start_time')


class CoachAvailabilityDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Manage individual availability slots."""
    serializer_class = CoachAvailabilitySerializer
    permission_classes = [permissions.IsAuthenticated, IsCoachOnly]
    queryset = CoachAvailability.objects.all()

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save()


# ── Memberships ────────────────────────────────────────────────────────────────

class MembershipListView(generics.ListAPIView):
    """List memberships. Staff sees all; trainees see only their own."""
    serializer_class = MembershipSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_staff:
            return Membership.objects.all().select_related('user', 'plan')
        return Membership.objects.filter(user=self.request.user).select_related('plan')


class MembershipDetailView(generics.RetrieveUpdateAPIView):
    """Get and update a membership."""
    serializer_class = MembershipSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrCoach]

    def get_queryset(self):
        if self.request.user.is_staff:
            return Membership.objects.all().select_related('user', 'plan')
        return Membership.objects.filter(user=self.request.user).select_related('plan')


# ── Sessions ───────────────────────────────────────────────────────────────────

class CoachingSessionListView(generics.ListCreateAPIView):
    """List and create coaching sessions."""
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return CoachingSessionCreateSerializer
        return CoachingSessionSerializer

    def get_queryset(self):
        qs = CoachingSession.objects.select_related(
            'membership__user', 'membership__plan'
        ).prefetch_related('feedback_entries', 'attendance')

        if not self.request.user.is_staff:
            qs = qs.filter(membership__user=self.request.user)

        membership_id = self.request.query_params.get('membership_id')
        if membership_id:
            qs = qs.filter(membership_id=membership_id)

        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)

        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date:
            qs = qs.filter(scheduled_start__gte=start_date)
        if end_date:
            qs = qs.filter(scheduled_end__lte=end_date)

        return qs.order_by('-scheduled_start')


class CoachingSessionDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Manage individual coaching sessions."""
    serializer_class = CoachingSessionSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrCoach]

    def get_queryset(self):
        qs = CoachingSession.objects.select_related(
            'membership__user', 'membership__plan'
        ).prefetch_related('feedback_entries', 'attendance')
        if self.request.user.is_staff:
            return qs
        return qs.filter(membership__user=self.request.user)

    def perform_destroy(self, instance):
        instance.cancel("Cancelled by user")


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def check_schedule_conflict(request):
    """Check for scheduling conflicts."""
    serializer = ScheduleConflictSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    conflicts = []

    conflicting_sessions = CoachingSession.objects.filter(
        status__in=['scheduled', 'confirmed', 'in_progress'],
        scheduled_start__lt=data['end_time'],
        scheduled_end__gt=data['start_time']
    ).select_related('membership__user')

    if data.get('exclude_session_id'):
        conflicting_sessions = conflicting_sessions.exclude(id=data['exclude_session_id'])

    for session in conflicting_sessions:
        conflicts.append({
            'session_id': session.id,
            'trainee': session.membership.user.get_full_name() or session.membership.user.username,
            'start_time': session.scheduled_start,
            'end_time': session.scheduled_end,
        })

    return Response({'is_available': len(conflicts) == 0, 'conflicts': conflicts})


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def reschedule_session(request, session_id):
    """Reschedule a coaching session."""
    try:
        session = CoachingSession.objects.get(id=session_id)
    except CoachingSession.DoesNotExist:
        return Response({'error': 'Session not found'}, status=status.HTTP_404_NOT_FOUND)

    if not request.user.is_staff and session.membership.user != request.user:
        return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

    serializer = RescheduleSessionSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    try:
        with transaction.atomic():
            session.reschedule(data['new_start_time'], data['new_end_time'])
            NotificationLog.objects.create(
                user=session.membership.user,
                notification_type='session_rescheduled',
                title='Session Rescheduled',
                message=f'Your session has been rescheduled to {data["new_start_time"].strftime("%Y-%m-%d %H:%M")}.'
            )
            return Response({
                'message': 'Session rescheduled successfully',
                'session': CoachingSessionSerializer(session).data
            })
    except ValidationError as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def session_checkin(request, session_id):
    """Check in to a session."""
    try:
        session = CoachingSession.objects.get(id=session_id)
    except CoachingSession.DoesNotExist:
        return Response({'error': 'Session not found'}, status=status.HTTP_404_NOT_FOUND)

    if session.membership.user != request.user and not request.user.is_staff:
        return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

    if session.status != 'scheduled':
        return Response({'error': 'Session is not in scheduled status'}, status=status.HTTP_400_BAD_REQUEST)

    session.check_in()
    attendance, created = SessionAttendance.objects.get_or_create(
        session=session, defaults={'check_in_time': timezone.now()}
    )
    if not created:
        attendance.check_in_time = timezone.now()
        attendance.save()

    return Response({'message': 'Checked in successfully', 'session': CoachingSessionSerializer(session).data})


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def session_checkout(request, session_id):
    """Check out from a session."""
    try:
        session = CoachingSession.objects.get(id=session_id)
    except CoachingSession.DoesNotExist:
        return Response({'error': 'Session not found'}, status=status.HTTP_404_NOT_FOUND)

    if session.membership.user != request.user and not request.user.is_staff:
        return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

    if session.status != 'in_progress':
        return Response({'error': 'Session is not in progress'}, status=status.HTTP_400_BAD_REQUEST)

    session.check_out()
    try:
        attendance = SessionAttendance.objects.get(session=session)
        attendance.check_out_time = timezone.now()
        attendance.save()
    except SessionAttendance.DoesNotExist:
        SessionAttendance.objects.create(session=session, check_out_time=timezone.now())

    return Response({'message': 'Checked out successfully', 'session': CoachingSessionSerializer(session).data})


# ── Feedback ───────────────────────────────────────────────────────────────────

class SessionFeedbackListView(generics.ListCreateAPIView):
    serializer_class = SessionFeedbackSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SessionFeedback.objects.filter(
            session_id=self.kwargs['session_id']
        ).select_related('author')

    def perform_create(self, serializer):
        session = CoachingSession.objects.get(id=self.kwargs['session_id'])
        if session.membership.user != self.request.user and not self.request.user.is_staff:
            raise permissions.PermissionDenied("You can only provide feedback for your own sessions.")
        serializer.save(
            session=session,
            author=self.request.user,
            is_coach_feedback=self.request.user.is_staff
        )


# ── Notes ──────────────────────────────────────────────────────────────────────

class MembershipNotesListView(generics.ListCreateAPIView):
    serializer_class = EnhancedMembershipNoteSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrCoach]

    def get_queryset(self):
        return EnhancedMembershipNote.objects.filter(
            membership_id=self.kwargs['membership_id'],
            parent_note__isnull=True
        ).select_related('author').prefetch_related('replies__author')

    def perform_create(self, serializer):
        membership = Membership.objects.get(id=self.kwargs['membership_id'])
        if not self.request.user.is_staff and membership.user != self.request.user:
            raise permissions.PermissionDenied("You can only add notes to your own memberships.")
        serializer.save(membership=membership, author=self.request.user)


class MembershipNoteDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EnhancedMembershipNoteSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = EnhancedMembershipNote.objects.select_related('author', 'membership')

    def perform_update(self, serializer):
        note = self.get_object()
        if note.author != self.request.user and not self.request.user.is_staff:
            raise permissions.PermissionDenied("You can only update your own notes.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.author != self.request.user and not self.request.user.is_staff:
            raise permissions.PermissionDenied("You can only delete your own notes.")
        instance.delete()


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def pin_note(request, note_id):
    """Pin or unpin a membership note (coach only)."""
    if not request.user.is_staff:
        return Response({'error': 'Only the coach can pin notes.'}, status=status.HTTP_403_FORBIDDEN)
    try:
        note = EnhancedMembershipNote.objects.get(id=note_id)
    except EnhancedMembershipNote.DoesNotExist:
        return Response({'error': 'Note not found'}, status=status.HTTP_404_NOT_FOUND)

    if note.is_pinned:
        note.unpin()
        message = 'Note unpinned'
    else:
        note.pin()
        message = 'Note pinned'

    return Response({'message': message, 'note': EnhancedMembershipNoteSerializer(note).data})


# ── Notifications ──────────────────────────────────────────────────────────────

class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return NotificationLog.objects.filter(user=self.request.user).order_by('-created_at')


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def mark_notification_read(request, notification_id):
    try:
        notification = NotificationLog.objects.get(id=notification_id, user=request.user)
        notification.mark_as_read()
        return Response({'message': 'Notification marked as read'})
    except NotificationLog.DoesNotExist:
        return Response({'error': 'Notification not found'}, status=status.HTTP_404_NOT_FOUND)
