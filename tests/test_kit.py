"""Offline checks for the public references and preview examples."""
import unittest
from unittest.mock import Mock, call

from examples import preview_construction, preview_feature
from tools import reference


class ReferenceTests(unittest.TestCase):
    def test_mcp_signatures_match_across_catalogs(self):
        spec = reference.read("docs/mcp/fontlab-mcp.json")
        tools = {t["name"]: t for t in spec["tools"]}
        self.assertEqual(len(tools), len(spec["tools"]))
        self.assertEqual(len(tools), spec["tool_count"])
        for catalog, appendix in [
            ("fontlab_python_api.json", "fontlab_python_api.llm.md"),
            ("fontlab_python_api_chat.json", "chat_system_prompt_appendix.md"),
        ]:
            summaries = reference.read("Resources/" + catalog)["mcp"]
            lines = (reference.ROOT / "Resources" / appendix).read_text(encoding="utf-8").splitlines()
            self.assertEqual(summaries.keys(), tools.keys())
            for name, tool in tools.items():
                with self.subTest(catalog=catalog, tool=name):
                    schema = tool["inputSchema"]
                    required = schema.get("required", [])
                    args = [p if p in required else p + "?" for p in schema["properties"]]
                    self.assertEqual(summaries[name]["r"], args)
                    self.assertEqual(summaries[name]["d"], tool["description"])
                    flag = "M" if summaries[name].get("m") else "R"
                    self.assertIn("\t".join([name, flag, ",".join(args), tool["description"]]), lines)

    def test_actions(self):
        actions = reference.read("Resources/fontlab_action_catalog.json")
        self.assertEqual(actions, reference.read("Resources/fontlab_python_api_chat.json")["actions"])
        ids = {action["id"] for action in actions}
        self.assertEqual(len(actions), len(ids))
        self.assertTrue({"add_stroke", "expand_stroke", "remove_stroke"} <= ids)

    def test_focused_and_complete_schemas(self):
        layer = reference.lookup_vfj("layers", focused=True)
        self.assertEqual(layer["topic"], "layer")
        self.assertIn("bones", layer["definition"]["properties"])
        self.assertIn("element", layer["related_topics"])
        self.assertNotIn("schema", layer)
        for topic in reference.lookup_vfj("overview")["topics"]:
            if topic == "overview":
                continue
            with self.subTest(topic=topic):
                schema = reference.lookup_vfj(topic)["schema"]
                self.assertIn(topic, schema["$defs"])
                self.assertTrue(set(reference.vfj_refs(schema)) <= schema["$defs"].keys())

    def test_plugin_symbols_and_search(self):
        plugins = reference.read("Resources/fontlab_plugin_api.json")
        members = [name for section in plugins["sections"] for name in section["members"]]
        self.assertCountEqual(members, plugins["symbols"].keys())
        self.assertEqual(reference.lookup_plugin("Tool.drag")["signature"], "Tool.drag(gesture)")
        self.assertIn({"kind": "plugin", "name": "Target.replace_nodes"},
                      reference.search("replace_nodes")["results"])
        self.assertIn({"kind": "mcp", "name": "apply_feature_edit"},
                      reference.search("proposal_id")["results"])


class PreviewTests(unittest.TestCase):
    def test_feature_preview_uses_only_context_and_preview(self):
        client = Mock()
        client.tools.return_value = [{"name": "get_feature_context"}, {"name": "preview_feature_edit"}]
        context = {"revision": "rev", "target": {"new": True, "target_id": "id"}}
        client.call.side_effect = [context, {"status": "preview"}]
        self.assertEqual(preview_feature.preview(client, 101), {"status": "preview"})
        self.assertEqual(client.call.call_count, 2)
        self.assertEqual(client.call.call_args_list[0], call("get_feature_context", font_id=101, tag="ss01"))
        request = client.call.call_args
        self.assertEqual(request.args, ("preview_feature_edit",))
        self.assertEqual(request.kwargs["font_id"], 101)
        self.assertEqual(request.kwargs["revision"], "rev")
        self.assertEqual(request.kwargs["edits"][0]["target_id"], "id")
        self.assertEqual(request.kwargs["samples"][1]["expect"], {"unchanged": True})

    def test_existing_feature_stops_before_preview(self):
        client = Mock()
        client.tools.return_value = [{"name": "get_feature_context"}, {"name": "preview_feature_edit"}]
        client.call.return_value = {"target": {"new": False}}
        with self.assertRaises(ValueError):
            preview_feature.preview(client, 101)
        client.call.assert_called_once()

    def test_missing_capabilities_send_no_requests(self):
        client = Mock()
        client.tools.return_value = [{"name": "build_glyph"}, {"name": "get_feature_context"}]
        with self.assertRaises(RuntimeError):
            preview_construction.preview(client, 101, "A.preview", "Regular", "=A")
        with self.assertRaises(RuntimeError):
            preview_feature.preview(client, 101)
        client.call.assert_not_called()
