"""Run before enabling a tenant. Exercises the installed image without API access."""

from runner import execute

FIXTURE = """<!doctype html><html lang="en"><title>AdPilot QA</title>
<main><h1>Fixture</h1><p>Local proof</p></main>
<script>document.body.innerHTML='broken'</script></html>"""


def main():
    checks = execute(FIXTURE, lambda: True, synthetic_diagnostics=True)
    expected = [
        dict(width=w, headings=1, title=True, main=True, missing_alt=0, overflow=False)
        for w in (390, 1440)
    ]
    if checks != expected:
        raise SystemExit(
            "Layout smoke failed. Check the image, resource limits and Chromium namespace policy."
        )
    print("Both viewports passed in the isolated worker.")


if __name__ == "__main__":
    main()
