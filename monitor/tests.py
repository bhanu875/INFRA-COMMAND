import datetime
import json
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from analytics.models import FundTrancheRelease
from governance.models import Contractor
from monitor.models import AreaProject, MilestoneStage, SubTask, InspectionLog, PlannedAudit
from monitor.views import get_global_metrics


class InfrastructureMonitorViewTests(TestCase):
    def setUp(self):
        self.client = Client()

        self.contractor = Contractor.objects.create(
            name="Alpha Infra Build Ltd",
            registration_id="REG-ALPHA-01",
            contact_person="V. Sharma",
            phone="+91 98000 11111",
            email="v.sharma@alphainfra.in",
            reliability_score=85,
            quality_rating=Decimal("4.50")
        )

        self.project = AreaProject.objects.create(
            title="West Industrial Corridor Substation",
            project_code="PRJ-TEST-01",
            area_zone="West Industrial",
            sector="Smart Power Grid",
            contractor=self.contractor,
            chief_engineer="Er. A. K. Gupta",
            location_landmark="Sector 5 Industrial Estate",
            sanctioned_budget_cr=Decimal("100.00"),
            released_funds_cr=Decimal("80.00"),
            spent_funds_cr=Decimal("70.00"),  # 70% financial
            physical_progress_pct=Decimal("40.00"),  # 40% physical -> 30% gap >= 20%
            start_date=datetime.date(2025, 1, 1),
            target_deadline=datetime.date(2026, 12, 31),
            status="On Track",
            daily_penalty_rate_lakhs=Decimal("1.00"),
        )

        self.milestone = MilestoneStage.objects.create(
            project=self.project,
            stage_order=1,
            title="Stage 1: Foundation Works",
            progress_pct=Decimal("0.00"),
            is_blocked=False,
        )

        self.subtask1 = SubTask.objects.create(
            milestone=self.milestone,
            title="Excavation and Piling",
            estimated_days=10,
            is_completed=False,
        )
        self.subtask2 = SubTask.objects.create(
            milestone=self.milestone,
            title="Concrete Base Pouring",
            estimated_days=15,
            is_completed=False,
        )

    def test_global_metrics_helper(self):
        metrics = get_global_metrics()
        self.assertEqual(metrics['total_active_projects'], 1)
        self.assertEqual(metrics['total_projects'], 1)
        self.assertEqual(metrics['total_sanctioned_budget_cr'], 100.0)
        self.assertEqual(metrics['total_spent_cr'], 70.0)
        self.assertEqual(metrics['fund_mismatch_count'], 1)
        self.assertEqual(metrics['blocked_projects_count'], 0)

    def test_explorer_view_filters(self):
        # Base page load
        response = self.client.get(reverse('monitor:explorer'))
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.project, response.context['projects'])

        # Zone filter match
        res_zone = self.client.get(reverse('monitor:explorer'), {'zone': 'West Industrial'})
        self.assertEqual(len(res_zone.context['projects']), 1)

        # Zone filter non-match
        res_zone_empty = self.client.get(reverse('monitor:explorer'), {'zone': 'North Zone'})
        self.assertEqual(len(res_zone_empty.context['projects']), 0)

        # Special Fund Mismatch filter
        res_mismatch = self.client.get(reverse('monitor:explorer'), {'status': 'Fund Mismatch'})
        self.assertEqual(len(res_mismatch.context['projects']), 1)

        # Search query
        res_search = self.client.get(reverse('monitor:explorer'), {'q': 'Substation'})
        self.assertEqual(len(res_search.context['projects']), 1)

    def test_dossier_view(self):
        response = self.client.get(reverse('monitor:dossier', kwargs={'pk': self.project.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['project'], self.project)
        self.assertEqual(len(response.context['milestones']), 1)

    def test_simulator_view(self):
        response = self.client.get(reverse('monitor:simulator'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['selected_project'], self.project)

    def test_contractors_view(self):
        response = self.client.get(reverse('monitor:contractors'))
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.contractor, response.context['contractors'])

    def test_manage_entry_create_project(self):
        data = {
            'action': 'create_project',
            'proj-title': 'North Corridor Flyover Extension',
            'proj-project_code': 'PRJ-NCF-99',
            'proj-area_zone': 'North Zone',
            'proj-sector': 'Roads & Bridges',
            'proj-contractor': self.contractor.id,
            'proj-chief_engineer': 'Er. R. K. Nair',
            'proj-location_landmark': 'Expressway Gate 4',
            'proj-sanctioned_budget_cr': '150.00',
            'proj-released_funds_cr': '50.00',
            'proj-spent_funds_cr': '20.00',
            'proj-start_date': '2026-01-01',
            'proj-target_deadline': '2027-12-31',
            'proj-status': 'On Track',
            'proj-daily_penalty_rate_lakhs': '0.75',
        }
        response = self.client.post(reverse('monitor:manage_entry'), data)
        new_project = AreaProject.objects.filter(project_code='PRJ-NCF-99').first()
        self.assertIsNotNone(new_project)
        self.assertRedirects(response, reverse('monitor:dossier', kwargs={'pk': new_project.pk}))
        # Verify 5 default milestone stages created
        self.assertEqual(new_project.milestones.count(), 5)
        # Verify starter subtasks created
        self.assertTrue(SubTask.objects.filter(milestone__project=new_project).exists())
        # Verify 4 FundTrancheRelease records created
        self.assertEqual(FundTrancheRelease.objects.filter(project=new_project).count(), 4)

    def test_manage_entry_create_inspection(self):
        data = {
            'action': 'create_inspection',
            'insp-project': self.project.id,
            'insp-inspector_name': 'Inspector Verma',
            'insp-inspection_date': '2026-06-15',
            'insp-physical_pct_recorded': '55.50',
            'insp-site_condition_tag': 'Satisfactory Work',
            'insp-remarks': 'Foundation reinforcement inspected and passed standard stress test.',
        }
        response = self.client.post(reverse('monitor:manage_entry'), data)
        self.assertRedirects(response, reverse('monitor:dossier', kwargs={'pk': self.project.pk}))
        self.project.refresh_from_db()
        # Verify project physical_progress_pct updated
        self.assertEqual(self.project.physical_progress_pct, Decimal('55.50'))

    def test_api_subtask_toggle(self):
        url = reverse('monitor:api_subtask_toggle', kwargs={'task_id': self.subtask1.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertTrue(json_data['success'])
        self.assertTrue(json_data['is_completed'])
        # 1 of 2 tasks completed -> stage progress = 50.0%
        self.assertEqual(json_data['stage_progress_pct'], 50.0)

    def test_api_milestone_blocker(self):
        url = reverse('monitor:api_milestone_blocker', kwargs={'stage_id': self.milestone.id})
        payload = json.dumps({'is_blocked': True, 'blocker_reason': 'High-tension cable issue'})
        response = self.client.post(url, data=payload, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertTrue(json_data['is_blocked'])
        self.assertEqual(json_data['project_status'], 'Blocked')
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, 'Blocked')

    def test_api_simulate(self):
        url = reverse('monitor:api_simulate', kwargs={'project_id': self.project.id})
        response = self.client.get(url, {
            'weather_days': '15',
            'land_months': '2.0',
            'material_inflation': '5.0',
            'shift_multiplier': '1.5',
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertGreater(data['net_delay_days'], 0)
        self.assertGreater(data['revised_budget_cr'], float(self.project.sanctioned_budget_cr))
        self.assertIn('recommendation', data)

    def test_plan_audit_submission(self):
        url = reverse('monitor:manage_entry')
        data = {
            'action': 'plan_audit',
            'audit_project_id': self.project.id,
            'audit_type': 'Quality & Materials Compliance',
            'scheduled_date': '2026-11-20',
            'scheduled_time': '10:30',
            'lead_auditor': 'Er. S. N. Patil',
            'auditor_designation': 'Superintending Engineer (Quality)',
            'mandatory_attendees': 'Resident Engineer, Quality Head',
            'required_documents': 'MB, Cube Test Records',
            'special_instructions': 'Core testing of pier cap.',
        }
        response = self.client.post(url, data)
        self.assertRedirects(response, reverse('monitor:dossier', kwargs={'pk': self.project.pk}))
        audit = PlannedAudit.objects.filter(project=self.project, lead_auditor='Er. S. N. Patil').first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.status, 'Scheduled')
        self.assertTrue(audit.notice_code.startswith('AUD-2026-PRJ-TEST-01-'))

    def test_api_dispatch_audit_notice(self):
        audit = PlannedAudit.objects.create(
            notice_code='AUD-2026-TEST-999',
            project=self.project,
            audit_type='Routine Surprise Vigilance',
            scheduled_date=datetime.date(2026, 11, 25),
            lead_auditor='Er. V. Deshmukh',
            status='Scheduled'
        )
        url = reverse('monitor:api_dispatch_audit_notice', kwargs={'audit_id': audit.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['audit']['status'], 'Notice Dispatched')
        audit.refresh_from_db()
        self.assertEqual(audit.status, 'Notice Dispatched')
        self.assertIsNotNone(audit.dispatched_at)

    def test_api_resolve_blocker(self):
        self.milestone.is_blocked = True
        self.milestone.blocker_reason = 'Environmental stop-work order'
        self.milestone.save()
        self.project.status = 'Blocked'
        self.project.save()

        url = reverse('monitor:api_resolve_blocker', kwargs={'stage_id': self.milestone.id})
        payload = json.dumps({'resolution_note': 'Environmental clearance decree issued by NGT tribunal.'})
        response = self.client.post(url, data=payload, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertFalse(data['is_blocked'])
        self.milestone.refresh_from_db()
        self.assertFalse(self.milestone.is_blocked)
        self.assertIn('RESOLVED', self.milestone.blocker_reason)
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, 'On Track')
