import io
import json
import runpy
import unittest
from contextlib import redirect_stdout
from email.message import Message
from pathlib import Path
from unittest.mock import patch


PLUGIN = Path(__file__).resolve().parents[1] / "plugins/chatgpt-share-md/bin/chatgpt_share_md.py"
main = runpy.run_path(str(PLUGIN))["main"]

URL = "https://chatgpt.com/share/first"
DATA = {"linear_conversation": [
    {"message": {"author": {"role": "user"}, "content": {"parts": ["hidden"]},
                 "metadata": {"is_visually_hidden_from_conversation": True}}},
    {"message": {"author": {"role": "user"}, "content": {"parts": ["hello"]}}}
]}


class ClaudePluginTests(unittest.TestCase):
    def convert(self, *responses):
        output = io.StringIO()
        for response in responses:
            if isinstance(response, io.BytesIO):
                response.headers = Message()
        with patch("urllib.request.urlopen", side_effect=responses) as get, redirect_stdout(output):
            self.assertEqual(main([URL + "/?tracking=1", "--stdout"]), 0)
        self.assertIn("## 1. User\n\nhello", output.getvalue())
        self.assertNotIn("hidden", output.getvalue())
        return [call.args[0].full_url for call in get.call_args_list]

    def test_direct(self):
        calls = self.convert(io.BytesIO(json.dumps(DATA).encode()))
        self.assertEqual(calls, ["https://chatgpt.com/backend-api/share/first"])

    def test_fallback(self):
        page = {"props": {"pageProps": {"serverResponse": {"data": DATA}}}}
        html = f'<script id="__NEXT_DATA__">{json.dumps(page)}</script>'.encode()
        for body in (
            b"null", b"{}", b"not JSON", b"", b'{"linear_conversation":[]}', TimeoutError(),
            json.dumps({**DATA, "title": ["invalid"]}).encode(),
            json.dumps({"linear_conversation": [*DATA["linear_conversation"], {"message": "invalid"}]}).encode(),
            b'{"linear_conversation":[{"message":{"content":"hello"}}]}',
            b'{"linear_conversation":[{"message":{"content":{"parts":"hello"}}}]}',
        ):
            with self.subTest(body=body):
                result = body if isinstance(body, Exception) else io.BytesIO(body)
                self.assertEqual(self.convert(result, io.BytesIO(html)),
                                 ["https://chatgpt.com/backend-api/share/first", URL])
