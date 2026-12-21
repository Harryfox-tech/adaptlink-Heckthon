"""Public onboarding without a shared developer secret; account checks remain."""
import unittest
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.services import auth_service


class PublicOrganizationAuthTests(unittest.TestCase):
    def setUp(self):
        self.database=patch.object(auth_service,'_conninfo',return_value=None)
        self.database.start()
        self.overrides=app.dependency_overrides.copy()
        app.dependency_overrides.clear()
        self.client=TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self.overrides)
        self.database.stop()

    def company(self):
        response=self.client.post('/api/v1/auth/companies/register',json={'name':'开放注册测试企业'})
        self.assertEqual(response.status_code,200,response.text)
        return response.json()['company_id']

    def account(self,role,**extra):
        body={'role':role,'email':f'public-{uuid.uuid4().hex}@example.test','password':'PublicOnboarding123!','display_name':'开放注册测试'}
        if role=='enterprise':body['company_id']=self.company()
        body.update(extra)
        response=self.client.post('/api/v1/auth/register',json=body)
        self.assertEqual(response.status_code,200,response.text)
        return body,response.json()

    def test_all_roles_can_register_and_login_without_developer_key(self):
        for role in ('school','enterprise','student'):
            body,registered=self.account(role)
            response=self.client.post('/api/v1/auth/login',json=body)
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()['user']['id'],registered['user']['id'])
            me=self.client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+response.json()['token']})
            self.assertEqual(me.json()['user']['role'],role)

    def test_password_and_enterprise_membership_are_still_required(self):
        body,_=self.account('enterprise')
        for changes in ({'password':'wrong-password'},{'company_id':None},{'company_id':self.company()},{'role':'school'}):
            response=self.client.post('/api/v1/auth/login',json={**body,**changes})
            self.assertEqual(response.status_code,401,response.text)
        registration={**body,'email':f'public-{uuid.uuid4().hex}@example.test','company_id':'missing-company'}
        self.assertEqual(self.client.post('/api/v1/auth/register',json=registration).status_code,400)

    def test_legacy_extra_key_is_ignored_and_not_in_public_contract(self):
        body,_=self.account('school',developer_key='obsolete-unused-value')
        self.assertEqual(self.client.post('/api/v1/auth/login',json=body).status_code,200)
        for name in ('AuthRegisterRequest','AuthLoginRequest','CompanyRegisterRequest'):
            self.assertNotIn('developer_key',app.openapi()['components']['schemas'][name]['properties'])

    def test_open_onboarding_does_not_open_organization_data(self):
        self.assertEqual(self.client.get('/api/v1/organization/research').status_code,401)
        _,student=self.account('student')
        response=self.client.get('/api/v1/organization/research',headers={'Authorization':'Bearer '+student['token']})
        self.assertEqual(response.status_code,403,response.text)


if __name__=='__main__':
    unittest.main()
