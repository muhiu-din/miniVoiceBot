import json
import unittest
from unittest.mock import Mock, patch
from company_selector import choose_tool
from company_tool import build_company_tool
import test_company_api


class SelectorTests(unittest.TestCase):
    def check(self, question, raw, expected):
        search = Mock()
        result = choose_tool(question, build_company_tool(search), lambda m, t: raw)
        search.assert_not_called()
        self.assertEqual(result["tool"] or result["decision"], expected)

    def test_decisions(self):
        for question, name, args, expected in [
            ("Where is order 1002?", "get_order_status", {"order_id":"1002"}, "get_order_status"),
            ("Check TKT-1001", "get_ticket_status", {"ticket_id":"TKT-1001"}, "get_ticket_status"),
            ("Refund time?", "search_company_knowledge", {"query":"Refund time?"}, "search_company_knowledge"),
            ("Order 1002", "get_order_status", {"order_id":"100"}, "invalid_output"),
            ("Order?", "get_order_status", {"order_id":"1002"}, "invalid_output"),
            ("Returns?", "search_company_knowledge", {"query":"returns","tenant":"x"}, "invalid_output"),
            ("Returns?", "delete", {}, "invalid_output"),
        ]:
            raw = json.dumps({"name":name,"arguments":args})
            self.check(question, "<tool_call>"+raw+"</tool_call>", expected)
        self.check("Hi","greeting","greeting")
        self.check("Track order","missing_order_id","missing_order_id")
        self.check("Hi","<tool_call>bad","invalid_output")


class EndpointTests(unittest.TestCase):
    setUp = test_company_api.CompanyTests.setUp
    create = test_company_api.CompanyTests.create

    def test_access(self):
        path = self.create()+"/select"
        with patch("company_selector.choose_tool",return_value={"decision":"greeting"}) as model:
            self.assertEqual(self.client.post(path,json={"query":"Hi"}).json()["tools_executed"],0)
            self.user = "other"
            self.assertEqual(self.client.post(path,json={"query":"Hi"}).status_code,404)
            model.assert_called_once()
