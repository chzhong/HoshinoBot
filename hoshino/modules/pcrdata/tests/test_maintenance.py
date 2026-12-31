import importlib
import json
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import MagicMock, patch


def setUpModule():
    global constants, maintenance, updater
    package = ModuleType("_pcrdata_maintenance_test")
    package.__path__ = [str(Path(__file__).resolve().parents[1])]
    restore = patch.dict(sys.modules, {package.__name__: package})
    restore.start()
    unittest.addModuleCleanup(restore.stop)
    constants = importlib.import_module(f"{package.__name__}.constants")
    maintenance = importlib.import_module(f"{package.__name__}.maintenance")
    updater = importlib.import_module(f"{package.__name__}.updater")


class MaintenanceTest(unittest.IsolatedAsyncioTestCase):
    async def test_uses_master_database_version(self):
        data = {"manifest_ver": "202612302145", "required_manifest_ver": "202612301934"}
        with (
            patch.object(constants, "APP_VERSION", "11.7.2"),
            patch.object(constants, "save_manifest_version") as save,
            patch.object(updater, "fetch_maintenance_status", return_value=data) as fetch,
        ):
            self.assertEqual(await updater.fetch_manifest_ver(), data["manifest_ver"])
        fetch.assert_called_once_with(constants.DEFAULT_VERSION)
        save.assert_called_once_with(data["manifest_ver"])

    async def test_missing_database_version_does_not_update_cache(self):
        with (
            patch.object(constants, "save_manifest_version") as save,
            patch.object(updater, "fetch_maintenance_status", return_value={"required_manifest_ver": "202612301934"}),
        ):
            with self.assertRaisesRegex(ValueError, "manifest_ver"):
                await updater.fetch_manifest_ver()
        save.assert_not_called()

    def test_business_error_is_reported_without_resending(self):
        body = {"data_headers": {"result_code": 107}, "data": {"server_error": {"status": 3}}}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(body).encode()
        with patch.object(maintenance, "urlopen", return_value=response) as request:
            with self.assertRaisesRegex(ValueError, "错误码 107"):
                maintenance.fetch_maintenance_status("12.6.1")
        request.assert_called_once()
        headers = {key.lower(): value for key, value in request.call_args.args[0].header_items()}
        self.assertEqual(headers["app-ver"], "12.6.1")
        self.assertNotIn("sid", headers)
