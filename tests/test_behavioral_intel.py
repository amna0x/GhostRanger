import unittest
import uuid
from datetime import datetime

from backend.config import NORMAL_IP
from backend.services.command_classifier import classify
from backend.services.detector import ThreatDetector


def event_for(command, persona="developer", user="amnak", parent=None):
    signal = classify(command, parent_name=parent)
    return {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.now().isoformat(),
        "user_id": user,
        "username": user,
        "hostname": "devbox",
        "device_id": "endpoint-test",
        "event_type": signal.action_type,
        "source": "unit_test",
        "feature_vector": {
            "action_type": signal.action_type,
            "location_ip": NORMAL_IP,
            "hour_of_day": 14,
            "day_of_week": 2,
            "resource_importance": signal.importance,
            "session_duration_sec": 60,
        },
        "metadata": {
            "command": command,
            "cmdline": command,
            "parent_name": parent,
            "process_image": command.split()[0],
            "process_username": user,
            "persona": persona,
            "reputation": signal.reputation,
            "classifier_tag": signal.tag,
            "is_safe_dev": signal.is_safe_dev,
            "is_dangerous": signal.is_dangerous,
            "hostname": "devbox",
            "username": user,
        },
    }


class BehavioralIntelTests(unittest.TestCase):
    def setUp(self):
        self.detector = ThreatDetector()

    def test_git_commit_normal(self):
        result = self.detector.analyze_event(event_for("git commit -m test"))
        self.assertEqual(result["status"], "Normal")

    def test_npm_install_normal(self):
        result = self.detector.analyze_event(event_for("npm install"))
        self.assertEqual(result["status"], "Normal")

    def test_encoded_powershell_critical(self):
        result = self.detector.analyze_event(event_for("powershell -enc VwByAGkAdABlAC0ASABvAHMAdAAgAGgAaQA="))
        self.assertEqual(result["severity"], "critical")
        self.assertEqual(result["status"], "CRITICAL THREAT")

    def test_firewall_disable_critical(self):
        result = self.detector.analyze_event(event_for("netsh advfirewall set allprofiles state off", persona="administrator"))
        self.assertEqual(result["severity"], "critical")
        self.assertEqual(result["status"], "CRITICAL THREAT")

    def test_ssh_localhost_suspicious(self):
        result = self.detector.analyze_event(event_for("ssh user@127.0.0.1"))
        self.assertIn(result["severity"], {"medium", "high"})
        self.assertEqual(result["status"], "Suspicious")

    def test_developer_activity_burst_normal(self):
        commands = [
            "code.exe C:\\repo",
            "npm install",
            "python main.py",
            "node server.js",
            "git status",
        ]
        results = [self.detector.analyze_event(event_for(cmd)) for cmd in commands]
        self.assertTrue(all(r["status"] == "Normal" for r in results if not r.get("suppressed")))

    def test_idle_system_no_suspicious_events(self):
        self.assertEqual(self.detector.get_alerts(), [])


if __name__ == "__main__":
    unittest.main()
