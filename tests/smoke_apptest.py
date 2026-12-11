import sys
from streamlit.testing.v1 import AppTest
at=AppTest.from_file("/workspace/ma-vision-dashboard/app.py",default_timeout=180).run()
def rep(tag):
    n=len(at.exception); print(tag,"exceptions:",n)
    if n: sys.exit(1)
rep("default")
# toggle public
at.radio(key="view_mode").set_value("Public Preview — Gated Granular Views").run(); rep("public")
at.radio(key="view_mode").set_value("Full Access").run()
for m in ["2027 (Approx.)","2026 → 2027 Change"]:
    at.radio(key="geo_mode").set_value(m).run(); rep("geo "+m)
    at.radio(key="car_mode").set_value(m).run(); rep("car "+m)
for metric in ["Mean annualized allowance","Median annualized allowance","$0 exam copay share","Total enrollment","Coverage %"]:
    for cov in ["Supplemental eyewear","Any supplemental vision"]:
        at.selectbox(key="metric").set_value(metric); at.radio(key="coverage").set_value(cov); at.radio(key="car_mode").set_value("2026 (Actual)"); at.radio(key="geo_mode").set_value("2026 (Actual)"); at.run(); rep(f"{metric}/{cov}")
at.selectbox(key="geo_state").set_value("PR").run(); rep("PR")
