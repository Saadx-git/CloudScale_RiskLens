import json

from ..config import get_settings


class FakeQueue:
    def __init__(self):
        self.messages: list[dict] = []

    def send(self, message: dict) -> None:
        self.messages.append(message)


class SqsQueue:
    def __init__(self):
        import boto3

        s = get_settings()
        self._c, self._url = boto3.client("sqs", region_name=s.region), s.jobs_queue_url

    def send(self, message: dict) -> None:
        self._c.send_message(QueueUrl=self._url, MessageBody=json.dumps(message))


_fake = FakeQueue()
_real: SqsQueue | None = None


def get_queue():
    global _real
    if get_settings().use_fakes:
        return _fake
    _real = _real or SqsQueue()
    return _real
