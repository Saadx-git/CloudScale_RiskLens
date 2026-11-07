import json

from ..config import get_settings


class FakeNotifier:
    def __init__(self):
        self.subscriptions: dict[str, str] = {}
        self.published: list[dict] = []

    def subscribe(self, email: str, user_id: str) -> str:
        arn = f"arn:fake:sub:{user_id}"
        self.subscriptions[arn] = email
        return arn

    def unsubscribe(self, arn: str) -> None:
        self.subscriptions.pop(arn, None)

    def subscription_status(self, arn: str) -> str:
        return "confirmed" if arn in self.subscriptions else "none"

    def publish(self, subject: str, message: str, user_id: str) -> str:
        self.published.append({"subject": subject, "message": message, "user_id": user_id})
        return f"fake-{len(self.published)}"


class SnsNotifier:
    def __init__(self):
        import boto3

        s = get_settings()
        self._c, self._topic = boto3.client("sns", region_name=s.region), s.alerts_topic_arn

    def subscribe(self, email: str, user_id: str) -> str:
        r = self._c.subscribe(TopicArn=self._topic, Protocol="email", Endpoint=email, ReturnSubscriptionArn=True,
                              Attributes={"FilterPolicy": json.dumps({"user_id": [user_id]})})
        return r["SubscriptionArn"]

    def unsubscribe(self, arn: str) -> None:
        if arn.startswith("arn:aws:sns"):  # a pending subscription cannot be unsubscribed until confirmed
            self._c.unsubscribe(SubscriptionArn=arn)

    def subscription_status(self, arn: str) -> str:
        """confirmed | pending | unknown (the role may lack sns:GetSubscriptionAttributes)."""
        if not arn.startswith("arn:aws:sns"):
            return "pending"  # SNS hands back "pending confirmation" instead of an ARN until the link is clicked
        try:
            pending = self._c.get_subscription_attributes(SubscriptionArn=arn)["Attributes"]["PendingConfirmation"]
            return "pending" if pending == "true" else "confirmed"
        except Exception as e:  # noqa: BLE001
            code = getattr(e, "response", {}).get("Error", {}).get("Code", "")
            return "unknown" if code in ("AccessDenied", "AuthorizationError", "AccessDeniedException") else "pending"

    def publish(self, subject: str, message: str, user_id: str) -> str:
        r = self._c.publish(TopicArn=self._topic, Subject=subject[:100], Message=message,
                            MessageAttributes={"user_id": {"DataType": "String", "StringValue": user_id}})
        return r["MessageId"]


_fake, _real = FakeNotifier(), None


def get_notifier():
    global _real
    if get_settings().use_fakes:
        return _fake
    _real = _real or SnsNotifier()
    return _real
