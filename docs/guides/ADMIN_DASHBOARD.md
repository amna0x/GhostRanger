# Admin SOC Dashboard

URL:

```text
http://localhost:5173/admin
```

Purpose: centralized live monitoring for security operations.

Panels:

- Live event feed
- Critical alerts
- Active users/devices
- Attack chain timeline
- Trust overview cards
- WebSocket status
- Telemetry health

Critical sound/toast triggers only for:

- privilege escalation
- firewall disable
- suspicious encoded command
- destructive file delete when critical
- service creation
- scheduled task creation
- persistence attempts
- antivirus disable
- confirmed attack chain

Normal development activity such as VS Code, npm, git, Python servers, package installs, and backend dev processes does not trigger critical sound.

User dashboard remains at:

```text
http://localhost:5173/
```

The user dashboard now has a top user switcher. In Live Monitoring Mode it shows the real endpoint identity instead of fake dataset users.
