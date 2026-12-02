from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, OpenApiResponse
from rest_framework.views import APIView

from accounts.models import User
from common.email import send_video_review_ready_email
from common.notifications import notify_video_approved
from common.permissions import IsCoach
from common.responses import success_response, error_response
from coaches.serializers import CoachStudentListSerializer
from students.models import AnalysisMovement, WrestlingVideo
from students.serializers import (
    AnalysisFrameSerializer,
    CoachFrameUpdateSerializer,
    CoachWrestlingVideoSerializer,
    CoachVideoReviewSerializer,
)


class CoachUserListView(APIView):
    permission_classes = [IsCoach]

    @extend_schema(
        summary="List assigned students",
        description=(
            "Returns students assigned to the logged-in coach "
            "(`coach_assigned` = current user)."
        ),
        responses={200: OpenApiResponse(description="Student list")},
        tags=["Coach API's"],
    )
    def get(self, request, *args, **kwargs):
        students = User.objects.filter(
            role=User.Roles.STUDENT,
            coach_assigned=request.user,
            is_active=True,
        ).order_by('first_name', 'last_name')
        serializer = CoachStudentListSerializer(
            students, many=True, context={'request': request}
        )
        return success_response("Users loaded", serializer.data)


class CoachVideoReviewView(APIView):
    permission_classes = [IsCoach]

    @extend_schema(
        summary="Approve or reject video",
        description=(
            "Body: `{ \"action\": \"approve\"|\"reject\", \"comment\": \"optional\" }`. "
            "Only when coach_review_status=PENDING."
        ),
        request=CoachVideoReviewSerializer,
        responses={
            200: OpenApiResponse(description="Review saved"),
            400: OpenApiResponse(description="Invalid state or payload"),
            404: OpenApiResponse(description="Not found"),
        },
        tags=["Coach API's"],
    )
    def post(self, request, video_id, *args, **kwargs):
        video = get_object_or_404(
            WrestlingVideo.objects.select_related('student', 'analysis').prefetch_related(
                'analysis__movements'
            ),
            id=video_id,
            coach=request.user,
        )
        if video.coach_review_status != WrestlingVideo.CoachReviewStatus.PENDING:
            return error_response(
                "Video is not pending coach review.",
                {"coach_review_status": video.coach_review_status},
            )

        serializer = CoachVideoReviewSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Validation failed", serializer.errors)

        action = serializer.validated_data['action']
        comment = (serializer.validated_data.get('comment') or '').strip()
        now = timezone.now()

        if action == 'approve':
            video.status = WrestlingVideo.Status.APPROVED
            video.coach_review_status = WrestlingVideo.CoachReviewStatus.APPROVED
        else:
            video.status = WrestlingVideo.Status.REJECTED
            video.coach_review_status = WrestlingVideo.CoachReviewStatus.REJECTED

        video.coach_review_comment = comment
        video.coach_reviewed_at = now
        video.save(
            update_fields=[
                'status',
                'coach_review_status',
                'coach_review_comment',
                'coach_reviewed_at',
                'updated_at',
            ]
        )
        send_video_review_ready_email(video)
        if action == 'approve':
            notify_video_approved(video)

        message = "Video approved" if action == 'approve' else "Video rejected"
        return success_response(
            message,
            CoachWrestlingVideoSerializer(video, context={'request': request}).data,
        )


class CoachFrameUpdateView(APIView):
    permission_classes = [IsCoach]

    def get_frame(self, request, video_id, frame_id):
        video = get_object_or_404(WrestlingVideo, id=video_id, coach=request.user)
        return get_object_or_404(
            AnalysisMovement.objects.select_related('analysis', 'analysis__video'),
            id=frame_id,
            analysis__video=video,
        )

    @extend_schema(
        summary="Edit AI frame + optional match fields",
        description=(
            "Single coach edit endpoint while video is PENDING review. "
            "Frame fields: phase, visual_description, technical_evaluation, "
            "coaching_prescription, timestamp_seconds, ai_score. "
            "Optional match-level (VideoAnalysis): winner, summary, overall_score "
            "(updates match_analysis JSON + summary/overall_score columns). "
            "This is the only coach frame/match edit endpoint."
        ),
        request=CoachFrameUpdateSerializer,
        responses={
            200: OpenApiResponse(description="Frame updated (and match fields if sent)"),
            400: OpenApiResponse(description="Validation or locked"),
            404: OpenApiResponse(description="Not found"),
        },
        tags=["Coach API's"],
    )
    def patch(self, request, video_id, frame_id, *args, **kwargs):
        frame = self.get_frame(request, video_id, frame_id)
        video = frame.analysis.video
        if video.coach_review_status != WrestlingVideo.CoachReviewStatus.PENDING:
            return error_response(
                "Frames can only be edited while the video is pending coach review.",
                {"coach_review_status": video.coach_review_status},
            )

        serializer = CoachFrameUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return error_response("Validation failed", serializer.errors)

        frame = serializer.update(frame, serializer.validated_data)
        frame.refresh_from_db()
        analysis = frame.analysis
        analysis.refresh_from_db()
        payload = AnalysisFrameSerializer(frame, context={'request': request}).data
        # Echo match-level values so the client can confirm without an extra GET.
        payload['winner'] = (analysis.match_analysis or {}).get('winner')
        payload['summary'] = analysis.summary
        payload['overall_score'] = (
            str(analysis.overall_score) if analysis.overall_score is not None else None
        )
        payload['match_analysis'] = analysis.match_analysis or {}
        return success_response("Frame updated", payload)
