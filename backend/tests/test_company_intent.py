import unittest
from unittest.mock import Mock
from company_selector import choose_intent, choose_tool
from company_tool import build_company_tool


class IntentTests(unittest.TestCase):
    def test_label_parser(self):
        search = Mock()
        tool = build_company_tool(search)
        for text, label, expected, args in [
            ("Order #1002?", "ORDER", "get_order_status", {"order_id":"1002"}),
            ("order 12 or 13", "ORDER", "missing_order_id", {}),
            ("Waiting 7 days", "ORDER", "missing_order_id", {}),
            ("Ticket tkt-123", "TICKET", "get_ticket_status", {"ticket_id":"TKT-123"}),
            ("Opening time?", "POLICY", tool.name, {"query":"Opening time?"}),
            ("Hi", "greeting", "greeting", {}),
            ("Hi", "ORDER 1002", "invalid_output", {}),
        ]:
            r = choose_intent(text, tool, lambda *_: label)
            self.assertEqual((r["tool"] or r["decision"],r["args"]), (expected,args))
        search.assert_not_called()

    def test_v1_reason(self):
        r = choose_tool("Hi", build_company_tool(Mock()), lambda *_:"<tool_call>bad</tool_call>")
        self.assertEqual(r["reason"], "invalid_json")

import test_company_api
from unittest.mock import patch


class IntentEndpoint(unittest.TestCase):
    setUp = test_company_api.CompanyTests.setUp
    create = test_company_api.CompanyTests.create

    def test_v2(self):
        path = self.create()+"/select?version=v2"
        with patch("company_selector.predict", return_value="POLICY") as model:
            data = self.client.post(path,json={"query":"When do you close?"}).json()
            self.assertEqual(data["version"], "v2")
            self.assertEqual(data["tool"], "search_company_knowledge")
            self.assertEqual(data["tools_executed"], 0)
            self.user = "other"
            self.assertEqual(self.client.post(path,json={"query":"Hi"}).status_code,404)
            model.assert_called_once()
