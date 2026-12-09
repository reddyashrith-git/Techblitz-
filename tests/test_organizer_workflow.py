from io import BytesIO
import unittest

from app import create_app
from config import Config
from models import db, Candidate


class OrganizerWorkflowConfig(Config):
    TESTING = True
    SECRET_KEY = 'organizer-workflow-test-key'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'


class OrganizerWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(OrganizerWorkflowConfig)
        self.context = self.app.app_context()
        self.context.push()
        self.client = self.app.test_client()
        response = self.client.post('/organizer/register', json={
            'full_name': 'Test Organizer',
            'email': 'organizer@example.test',
            'password': 'test-password-123',
            'organization_name': 'Test Organization',
        })
        self.assertEqual(response.status_code, 200)

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def create_draft(self):
        response = self.client.post('/api/organizer/tests', json={
            'name': 'Imported Questions Test',
            'duration_minutes': 20,
            'status': 'DRAFT',
        })
        self.assertEqual(response.status_code, 200)
        return response.get_json()['test']

    def test_create_test_import_publish_and_candidate_access(self):
        wizard = self.client.get('/organizer/tests/new')
        self.assertEqual(wizard.status_code, 200)
        self.assertIn(b'Test Name', wizard.data)
        self.assertIn(b'Drop your question file here', wizard.data)

        test = self.create_draft()
        self.assertEqual(
            self.client.post(f"/api/organizer/tests/{test['id']}/status", json={'status': 'ACTIVE'}).status_code,
            400
        )

        csv_content = (
            'Question,Option A,Option B,Option C,Option D,Correct Answer,Marks\n'
            'Pick the first answer,Alpha,Beta,Gamma,Delta,A,2\n'
        )
        preview = self.client.post(
            '/api/organizer/questions/import-preview',
            data={'file': (BytesIO(csv_content.encode('utf-8')), 'questions.csv')},
            content_type='multipart/form-data',
        )
        self.assertEqual(preview.status_code, 200)
        questions = preview.get_json()['records']
        self.assertEqual(preview.get_json()['valid_count'], 1)

        imported = self.client.post('/api/organizer/questions/import-confirm', json={
            'test_id': test['id'],
            'records': questions,
        })
        self.assertEqual(imported.status_code, 200)
        self.assertEqual(imported.get_json()['created'], 1)

        published = self.client.post(
            f"/api/organizer/tests/{test['id']}/status",
            json={'status': 'ACTIVE'},
        )
        self.assertEqual(published.status_code, 200)
        candidate_link = published.get_json()['candidate_link']
        self.assertTrue(candidate_link.endswith('/take/' + test['access_link']))
        self.assertEqual(self.client.get(f"/take/{test['access_link']}").status_code, 200)

        candidate_response = self.client.post(
            f"/api/candidate/access/{test['access_link']}",
            json={'name': 'Candidate One', 'email': 'candidate@example.test'},
        )
        self.assertEqual(candidate_response.status_code, 200)
        self.assertEqual(candidate_response.get_json()['redirect'], '/instructions')
        started = self.client.post('/api/candidate/start')
        self.assertEqual(started.status_code, 200)
        self.assertEqual(started.get_json()['status'], 'ACTIVE')
        submitted = self.client.post('/api/candidate/submit')
        self.assertEqual(submitted.status_code, 200)

        results = self.client.get(f"/organizer/tests/{test['id']}/results")
        self.assertEqual(results.status_code, 200)
        self.assertIn(b'candidate@example.test', results.data)
        candidate = Candidate.query.filter_by(email='candidate@example.test').first()
        scorecard = self.client.get(
            f"/organizer/tests/{test['id']}/results/{candidate.id}"
        )
        self.assertEqual(scorecard.status_code, 200)
        workbook = self.client.get(f"/organizer/tests/{test['id']}/results.xlsx")
        self.assertEqual(workbook.status_code, 200)
        self.assertEqual(
            workbook.mimetype,
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

    def test_another_organization_cannot_manage_test(self):
        test = self.create_draft()
        other_client = self.app.test_client()
        registered = other_client.post('/organizer/register', json={
            'full_name': 'Other Organizer',
            'email': 'other@example.test',
            'password': 'other-password-123',
            'organization_name': 'Other Organization',
        })
        self.assertEqual(registered.status_code, 200)
        response = other_client.post(
            f"/api/organizer/tests/{test['id']}/status",
            json={'status': 'ACTIVE'},
        )
        self.assertEqual(response.status_code, 404)
        export = other_client.get(f"/organizer/tests/{test['id']}/results.xlsx")
        self.assertEqual(export.status_code, 404)


if __name__ == '__main__':
    unittest.main()
