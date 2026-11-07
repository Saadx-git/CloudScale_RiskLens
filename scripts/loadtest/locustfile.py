"""Scaling demo: locust -f scripts/loadtest/locustfile.py --host http://<alb-dns> -u 60 -r 5 -t 10m --headless
Needs LOADTEST_KEY (the value of SSM /risklens/loadtest/key). Through CloudFront use the site URL as --host: only /api/* reaches the ALB,
so the health ping defaults to /api/v1/healthz (set HEALTH_PATH=/healthz when --host is the ALB itself). scripts/drills/load_test.py wraps all this."""
import os

from locust import HttpUser, between, task


class Burner(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def burn(self):
        self.client.post("/api/v1/loadtest/burn", headers={"X-Loadtest-Key": os.environ["LOADTEST_KEY"]}, name="burn")

    @task(1)
    def health(self):
        self.client.get(os.environ.get("HEALTH_PATH", "/api/v1/healthz"), name="healthz")
