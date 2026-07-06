from . import admin, auth, capability, functional, oem, planner, results, vuln

routers = [
    auth.router,
    oem.router,
    functional.router,
    vuln.router,
    capability.router,
    planner.router,
    results.router,
    admin.router,
]
