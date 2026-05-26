"""HTTP route modules. Each router groups a single concern.

Routes are mounted in `backend.main`. Service singletons are imported from
`backend.app_context` to avoid circular imports while keeping routers thin.
"""
