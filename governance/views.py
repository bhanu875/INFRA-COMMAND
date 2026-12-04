import datetime
import json
from decimal import Decimal
from django.contrib import messages
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from monitor.models import AreaProject
from .models import CitizenVerification, Contractor, ShowCauseNotice


# ------------------------------------------------------------------------------
# 1. Page 6: Contractor Scorecards & Official Show-Cause Notice Studio
# ------------------------------------------------------------------------------

def contractors_view(request):
    """
    Page 6: Contractor Scorecards & Official Show-Cause Notice Studio (/governance/contractors/)
    Lists prequalified contractors, flags blacklisting status, isolates delayed,
    blocked, or fund-mismatch contracts, and facilitates official Show-Cause Notice generation.
    """
    contractors = Contractor.objects.prefetch_related('projects').all().order_by('name')

    all_projects = AreaProject.objects.select_related('contractor').all().order_by('contractor__name', '-start_date')

    # Contracts eligible for statutory intervention (Delayed, Blocked, or Fund Mismatch >= 20%)
    actionable_projects = [
        p for p in all_projects
        if p.status in ['Delayed', 'Blocked'] or p.has_fund_mismatch
    ]

    recent_notices = ShowCauseNotice.objects.select_related(
        'project', 'contractor'
    ).all().order_by('-issued_date')[:10]

    context = {
        'contractors': contractors,
        'actionable_projects': actionable_projects,
        'recent_notices': recent_notices,
    }
    return render(request, 'governance/contractors.html', context)


@csrf_exempt
@require_POST
def api_toggle_blacklist(request, contractor_id):
    """
    POST /governance/api/contractor/<int:contractor_id>/blacklist/+
    Toggles the contractor's debarred / blacklisted status.
    """
    contractor = get_object_or_404(Contractor, pk=contractor_id)
    contractor.is_blacklisted = not contractor.is_blacklisted
    contractor.save(update_fields=['is_blacklisted'])

    status_str = "Debarred / Blacklisted" if contractor.is_blacklisted else "Good Standing (Active)"

    return JsonResponse({
        'success': True,
        'contractor_id': contractor.id,
        'contractor_name': contractor.name,
        'is_blacklisted': contractor.is_blacklisted,
        'message': f"Contractor '{contractor.name}' status updated to: {status_str}.",
    })


@csrf_exempt
@require_POST
def api_create_notice(request):
    """
    POST /governance/api/notice/create/
    Records an official statutory ShowCauseNotice in the database and returns details.
    """
    data = {}
    if request.body:
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            data = request.POST
    else:
        data = request.POST

    project_id = data.get('project_id')
    project = get_object_or_404(AreaProject.objects.select_related('contractor'), pk=project_id)

    violation_type = data.get('violation_type', 'Delay Overrun')
    delay_days_cited = int(data.get('delay_days_cited', project.delay_days))
    penalty_lakhs = Decimal(str(data.get('penalty_lakhs', project.total_penalty_lakhs)))
    official_remarks = str(data.get('official_remarks', '')).strip() or (
        f"Unexcused default cited under Clause 14 of EPC Agreement for {project.title}. "
        f"Liquidated damages of ₹{penalty_lakhs} Lakhs accrued."
    )

    # 15-day statutory response deadline
    today = timezone.localdate()
    response_deadline = today + datetime.timedelta(days=15)

    timestamp_suffix = int(timezone.now().timestamp()) % 100000
    notice_number = f"SCN-2026-{project.project_code}-{timestamp_suffix}"

    notice = ShowCauseNotice.objects.create(
        notice_number=notice_number,
        project=project,
        contractor=project.contractor,
        issued_date=today,
        delay_days_cited=delay_days_cited,
        penalty_lakhs=penalty_lakhs,
        violation_type=violation_type,
        official_remarks=official_remarks,
        response_deadline=response_deadline,
    )

    return JsonResponse({
        'success': True,
        'notice': {
            'id': notice.id,
            'notice_number': notice.notice_number,
            'project_code': project.project_code,
            'project_title': project.title,
            'contractor_name': project.contractor.name,
            'contractor_reg': project.contractor.registration_id,
            'contact_person': project.contractor.contact_person,
            'chief_engineer': project.chief_engineer,
            'violation_type': notice.violation_type,
            'delay_days_cited': notice.delay_days_cited,
            'penalty_lakhs': float(notice.penalty_lakhs),
            'issued_date': notice.issued_date.strftime("%B %d, %Y"),
            'response_deadline': notice.response_deadline.strftime("%B %d, %Y"),
            'official_remarks': notice.official_remarks,
            'sanctioned_budget_cr': float(project.sanctioned_budget_cr),
            'spent_funds_cr': float(project.spent_funds_cr),
            'physical_progress_pct': float(project.physical_progress_pct),
            'financial_progress_pct': float(project.financial_progress_pct),
        }
    })


# ------------------------------------------------------------------------------
# 2. Page 7: Public Citizen Transparency Beacon
# ------------------------------------------------------------------------------

def _calculate_trust_meter(project):
    """Computes community trust percentage from citizen verification logs."""
    verifications = project.citizen_verifications.all()
    total = verifications.count()
    if total == 0:
        return {'trust_pct': 100, 'total': 0, 'active': 0, 'idle': 0, 'quality': 0, 'tag': 'Nominal (No Reports)'}

    active = verifications.filter(observation_status='Work Actively Moving').count()
    idle = verifications.filter(observation_status='Site Idle / No Workers').count()
    quality = verifications.filter(observation_status='Quality Issue Spotted').count()

    pct = round((active / total) * 100)
    if pct >= 80:
        tag = 'High Community Trust'
    elif pct >= 50:
        tag = 'Moderate Trust (Watchlist)'
    else:
        tag = 'Low Trust (Critical Scrutiny)'

    return {
        'trust_pct': pct,
        'total': total,
        'active': active,
        'idle': idle,
        'quality': quality,
        'tag': tag,
    }


def public_beacon_view(request, public_slug=None):
    """
    Page 7: Public Citizen Transparency Beacon (/governance/beacon/ & /governance/verify/<slug>/)
    Public transparency portal displaying the Milestone Road-Sign, budget outlays,
    contractor identity, and interactive Citizen Ground-Truth poll reporting.
    """
    all_projects = AreaProject.objects.select_related('contractor').all().order_by('title')

    selected_project = None
    if public_slug:
        selected_project = get_object_or_404(
            AreaProject.objects.select_related('contractor').prefetch_related('milestones__subtasks', 'citizen_verifications'),
            public_slug=public_slug
        )
    else:
        project_param = request.GET.get('project')
        if project_param:
            selected_project = AreaProject.objects.filter(
                Q(project_code=project_param) | Q(public_slug=project_param) | Q(id__iexact=project_param)
            ).first()

        if not selected_project and all_projects.exists():
            selected_project = all_projects.first()

    # Handle Citizen Ground-Truth Observation submission
    if request.method == 'POST' and selected_project:
        citizen_name = request.POST.get('citizen_name', '').strip() or 'Anonymous Citizen'
        locality = request.POST.get('locality', '').strip() or 'Local Ward Resident'
        observation_status = request.POST.get('observation_status', 'Work Actively Moving')
        comment = request.POST.get('comment', '').strip()

        verification = CitizenVerification.objects.create(
            project=selected_project,
            citizen_name=citizen_name,
            locality=locality,
            observation_status=observation_status,
            comment=comment,
        )

        trust_stats = _calculate_trust_meter(selected_project)

        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('accept', '')
        if is_ajax:
            return JsonResponse({
                'success': True,
                'message': f"Thank you, {citizen_name}. Your ground-truth observation has been recorded onto the Public Transparency Ledger.",
                'trust_stats': trust_stats,
                'verification': {
                    'citizen_name': verification.citizen_name,
                    'locality': verification.locality,
                    'observation_status': verification.observation_status,
                    'comment': verification.comment,
                    'created_at': verification.created_at.strftime("%b %d, %Y %H:%M"),
                }
            })

        messages.success(
            request,
            f"Thank you, {citizen_name}. Your ground-truth site observation has been recorded onto the Public Transparency Ledger."
        )

        if public_slug:
            return redirect('governance:public_beacon_verify', public_slug=public_slug)
        else:
            return redirect(f"{request.path}?project={selected_project.project_code}")

    trust_stats = _calculate_trust_meter(selected_project) if selected_project else None
    milestones = selected_project.milestones.order_by('stage_order') if selected_project else []
    verifications = selected_project.citizen_verifications.order_by('-created_at') if selected_project else []

    context = {
        'all_projects': all_projects,
        'selected_project': selected_project,
        'milestones': milestones,
        'verifications': verifications,
        'trust_stats': trust_stats,
    }
    return render(request, 'governance/public_beacon.html', context)
