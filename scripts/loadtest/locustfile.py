"""Scaling demo: locust -f scripts/loadtest/locustfile.py --host http://<alb-dns> -u 60 -r 5 -t 10m --headless
Needs LOADTEST_KEY (the value of SSM /risklens/loadtest/key)."""
import os

from locust import HttpUser, between, task


class Burner(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def burn(self):
        self.client.post("/api/v1/loadtest/burn", headers={"X-Loadtest-Key": os.environ["LOADTEST_KEY"]}, name="burn")

    @task(1)
    def health(self):
        self.client.get("/healthz", name="healthz")
