import datetime
import json
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse

from governance.models import Contractor, ShowCauseNotice, CitizenVerification
from monitor.models import AreaProject


class GovernanceAppTests(TestCase):
    def setUp(self):
        self.client = Client()

        self.contractor = Contractor.objects.create(
            name="Apex Infra Engineering Ltd",
            registration_id="INF-APX-GOV",
            contact_person="R. Sharma",
            phone="+91 98000 12345",
            email="contact@apexinfra.in",
            reliability_score=92,
            quality_rating=Decimal("4.75"),
            is_blacklisted=False,
        )

        self.project = AreaProject.objects.create(
            title="East Corridor Highway",
            project_code="PRJ-GOV-01",
            public_slug="prj-gov-01-east-corridor",
            area_zone="East Corridor",
            sector="Roads & Bridges",
            contractor=self.contractor,
            chief_engineer="Er. S. Kulkarni",
            location_landmark="Km 15 Bypass",
            sanctioned_budget_cr=Decimal("150.00"),
            released_funds_cr=Decimal("100.00"),
            spent_funds_cr=Decimal("90.00"),
            physical_progress_pct=Decimal("50.00"),
            start_date=datetime.date(2025, 1, 1),
            target_deadline=datetime.date(2026, 9, 1),  # Overdue
            status="Delayed",
            daily_penalty_rate_lakhs=Decimal("1.20"),
        )

    def test_contractors_page_render(self):
        url = reverse('governance:contractors')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'governance/contractors.html')
        self.assertIn(self.contractor, response.context['contractors'])
        self.assertIn(self.project, response.context['actionable_projects'])

    def test_api_toggle_blacklist(self):
        url = reverse('governance:api_toggle_blacklist', kwargs={'contractor_id': self.contractor.id})
        # Toggle 1: False -> True
        res1 = self.client.post(url)
        self.assertEqual(res1.status_code, 200)
        data1 = res1.json()
        self.assertTrue(data1['success'])
        self.assertTrue(data1['is_blacklisted'])
        self.contractor.refresh_from_db()
        self.assertTrue(self.contractor.is_blacklisted)

        # Toggle 2: True -> False
        res2 = self.client.post(url)
        data2 = res2.json()
        self.assertFalse(data2['is_blacklisted'])
        self.contractor.refresh_from_db()
        self.assertFalse(self.contractor.is_blacklisted)

    def test_api_create_notice(self):
        url = reverse('governance:api_create_notice')
        payload = {
            'project_id': self.project.id,
            'violation_type': 'Delay Overrun',
            'delay_days_cited': 75,
            'penalty_lakhs': '90.00',
            'official_remarks': 'Unexcused delay of 75 days past target deadline.',
        }
        response = self.client.post(url, data=json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['notice']['project_code'], 'PRJ-GOV-01')
        self.assertTrue(ShowCauseNotice.objects.filter(project=self.project).exists())

    def test_public_beacon_directory_render(self):
        url = reverse('governance:public_beacon')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'governance/public_beacon.html')
        self.assertEqual(response.context['selected_project'], self.project)

    def test_public_beacon_verify_slug_render(self):
        url = reverse('governance:public_beacon_verify', kwargs={'public_slug': self.project.public_slug})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['selected_project'], self.project)

    def test_citizen_verification_post(self):
        url = reverse('governance:public_beacon_verify', kwargs={'public_slug': self.project.public_slug})
        post_data = {
            'citizen_name': 'Kavita Joshi',
            'locality': 'Km 15 Sector 4',
            'observation_status': 'Work Actively Moving',
            'comment': 'Observed bituminous paving machine on site today.',
        }
        response = self.client.post(url, post_data)
        # Should redirect back to verify page
        self.assertRedirects(response, url)
        # Verify CitizenVerification record saved
        self.assertTrue(CitizenVerification.objects.filter(
            project=self.project,
            citizen_name='Kavita Joshi',
            observation_status='Work Actively Moving'
        ).exists())

    def test_citizen_verification_ajax(self):
        url = reverse('governance:public_beacon_verify', kwargs={'public_slug': self.project.public_slug})
        post_data = {
            'citizen_name': 'Aarav Mehta',
            'locality': 'Ward 12 Resident',
            'observation_status': 'Site Idle / No Workers',
            'comment': 'No construction equipment or staff observed on site.',
        }
        response = self.client.post(
            url,
            post_data,
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
            HTTP_ACCEPT='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('trust_stats', data)
        self.assertEqual(data['verification']['citizen_name'], 'Aarav Mehta')
        self.assertTrue(CitizenVerification.objects.filter(
            project=self.project,
            citizen_name='Aarav Mehta',
            observation_status='Site Idle / No Workers'
        ).exists())
