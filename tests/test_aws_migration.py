from decimal import Decimal
import json
import os
from pathlib import Path
import sys
import unittest

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from boto3.dynamodb.types import TypeDeserializer
from botocore.exceptions import ClientError

import app as tick_app
import database
import notifications
import setup_dynamodb

_DESER = TypeDeserializer()


def _assert_no_floats(val, path="root"):
    if isinstance(val, float):
        raise TypeError(f"Float types are not supported by DynamoDB at {path}: {val!r}")
    if isinstance(val, dict):
        for k, v in val.items():
            _assert_no_floats(v, f"{path}.{k}")
    elif isinstance(val, list):
        for i, v in enumerate(val):
            _assert_no_floats(v, f"{path}[{i}]")


def _to_stored_decimals(val):
    if isinstance(val, bool):
        return val
    if isinstance(val, int):
        return Decimal(val)
    if isinstance(val, Decimal):
        return val
    if isinstance(val, dict):
        return {k: _to_stored_decimals(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_to_stored_decimals(v) for v in val]
    return val


def _client_error(code, msg="Error", reasons=None):
    err = {"Error": {"Code": code, "Message": msg}}
    if reasons is not None:
        err["CancellationReasons"] = reasons
    return ClientError(err, "AwsMockOp")


class MockTable:
    def __init__(self, spec):
        self.spec = spec
        self.name = spec["TableName"]
        self.keys = [k["AttributeName"] for k in spec["KeySchema"]]
        self.rows = {}

    def _key_tuple(self, item):
        return tuple(_to_stored_decimals(item[k]) for k in self.keys)

    def put_item(self, Item, ConditionExpression=None):
        _assert_no_floats(Item)
        stored = _to_stored_decimals(Item)
        kt = self._key_tuple(stored)
        if ConditionExpression and "attribute_not_exists" in ConditionExpression:
            if kt in self.rows:
                raise _client_error("ConditionalCheckFailedException", "Already exists")
        self.rows[kt] = stored
        return {"ResponseMetadata": {"HTTPStatusCode": 200}}

    def get_item(self, Key, ConsistentRead=False):
        _assert_no_floats(Key)
        kt = self._key_tuple(Key)
        item = self.rows.get(kt)
        return {"Item": dict(item)} if item is not None else {}

    def scan(self, Select=None, ExclusiveStartKey=None, **kwargs):
        items = [dict(v) for v in self.rows.values()]
        if Select == "COUNT":
            return {"Count": len(items)}
        return {"Items": items}

    def query(self, IndexName=None, KeyConditionExpression=None, ScanIndexForward=True, ConsistentRead=False):
        expr = KeyConditionExpression.get_expression()
        attr_name = expr["values"][0].name
        target_val = _to_stored_decimals(expr["values"][1])
        matched = [dict(v) for v in self.rows.values() if v.get(attr_name) == target_val]
        if IndexName == "user_id-created_at-index":
            matched.sort(key=lambda r: r.get("created_at", ""), reverse=not ScanIndexForward)
        return {"Items": matched}


class MockDynamoDB:
    def __init__(self):
        self.tables = {}

    def Table(self, name):
        if name not in self.tables:
            raise _client_error("ResourceNotFoundException", f"Missing table {name}")
        return self.tables[name]

    def describe_table(self, TableName):
        if TableName not in self.tables:
            raise _client_error("ResourceNotFoundException", f"Missing table {TableName}")
        return {"Table": {"TableName": TableName, "TableStatus": "ACTIVE"}}

    def create_table(self, **spec):
        tname = spec["TableName"]
        if tname in self.tables:
            raise _client_error("ResourceInUseException", f"Exists {tname}")
        self.tables[tname] = MockTable(spec)
        return {"TableDescription": {"TableName": tname, "TableStatus": "CREATING"}}

    def get_waiter(self, name):
        class _Waiter:
            def wait(self_inner, **kw):
                return None

        return _Waiter()

    def transact_write_items(self, TransactItems):
        reasons = []
        parsed_ops = []
        has_conflict = False
        for entry in TransactItems:
            put = entry["Put"]
            tbl = self.Table(put["TableName"])
            py_item = {k: _DESER.deserialize(v) for k, v in put["Item"].items()}
            kt = tbl._key_tuple(py_item)
            cond = put.get("ConditionExpression", "")
            if "attribute_not_exists" in cond and kt in tbl.rows:
                has_conflict = True
                reasons.append({"Code": "ConditionalCheckFailed"})
            else:
                reasons.append({"Code": "None"})
            parsed_ops.append((tbl, py_item))
        if has_conflict:
            raise _client_error("TransactionCanceledException", "Conflict", reasons=reasons)
        for tbl, py_item in parsed_ops:
            tbl.put_item(Item=py_item)


class MockSNSTopicBroker:
    """
    Simulates AWS SNS email topic delivery semantics:
    only confirmed topic subscribers receive published emails; a customer_email
    MessageAttribute is metadata only and does not send directly to that address.
    """

    def __init__(self, topic_arn: str, confirmed_subscribers: list[str]):
        self.topic_arn = topic_arn
        self.confirmed_subscribers = list(confirmed_subscribers)
        self.delivered_emails: list[dict] = []

    def publish(self, TopicArn, Subject, Message, MessageAttributes=None):
        if TopicArn != self.topic_arn:
            raise _client_error("NotFound", f"Unknown topic {TopicArn}")
        for recipient in self.confirmed_subscribers:
            self.delivered_emails.append(
                {
                    "to": recipient,
                    "subject": Subject,
                    "message": Message,
                    "attributes": MessageAttributes or {},
                }
            )
        return {"MessageId": f"msg-{len(self.delivered_emails)}"}


class TestAWSMigration(unittest.TestCase):
    def setUp(self):
        self.mock_ddb = MockDynamoDB()
        self._orig_ddb_res = database.get_dynamodb_resource
        self._orig_ddb_cli = database.get_dynamodb_client
        self._orig_sns_cli = notifications.get_sns_client
        database.get_dynamodb_resource = lambda: self.mock_ddb
        database.get_dynamodb_client = lambda: self.mock_ddb

        self.client = tick_app.app.test_client()

    def tearDown(self):
        database.get_dynamodb_resource = self._orig_ddb_res
        database.get_dynamodb_client = self._orig_ddb_cli
        notifications.get_sns_client = self._orig_sns_cli
        for k in (
            "APP_ENV",
            "FLASK_SECRET_KEY",
            "TICK_DEMO_PASSWORD",
            "DYNAMODB_ENDPOINT_URL",
            "SNS_BOOKING_TOPIC_ARN",
            "SNS_DEMO_SUBSCRIBER_EMAIL",
        ):
            os.environ.pop(k, None)

    def _actions_for_resource(self, policy: dict, resource_suffix: str) -> set[str]:
        actions: set[str] = set()
        for stmt in policy["Statement"]:
            if stmt.get("Effect") != "Allow":
                continue
            res = stmt.get("Resource", [])
            resources = [res] if isinstance(res, str) else list(res)
            if any(r.endswith(resource_suffix) for r in resources):
                act = stmt.get("Action", [])
                actions.update([act] if isinstance(act, str) else act)
        return actions

    def test_ec2_iam_policy_has_transact_write_and_least_privilege(self):
        policy_path = PROJECT_DIR / "aws" / "ec2-iam-policy.json"
        policy = json.loads(policy_path.read_text(encoding="utf-8"))

        bookings_actions = self._actions_for_resource(policy, ":table/tick_bookings")
        seats_actions = self._actions_for_resource(policy, ":table/tick_booked_seats")
        sns_actions = self._actions_for_resource(policy, ":tick-booking-notifications")

        self.assertIn("dynamodb:TransactWriteItems", bookings_actions)
        self.assertIn("dynamodb:TransactWriteItems", seats_actions)
        self.assertIn("dynamodb:PutItem", bookings_actions)
        self.assertIn("dynamodb:PutItem", seats_actions)
        self.assertIn("sns:Publish", sns_actions)

        # Ensure runtime policy contains no wildcard resources or admin table DDL actions
        for stmt in policy["Statement"]:
            res = stmt.get("Resource", [])
            resources = [res] if isinstance(res, str) else list(res)
            self.assertNotIn("*", resources)
            acts = stmt.get("Action", [])
            act_list = [acts] if isinstance(acts, str) else list(acts)
            self.assertNotIn("dynamodb:CreateTable", act_list)
            self.assertNotIn("dynamodb:DeleteTable", act_list)

    def test_no_hardcoded_aws_keys_or_passwords_in_code(self):
        files_to_check = (
            "app.py",
            "database.py",
            "notifications.py",
            "setup_dynamodb.py",
            "templates/login.html",
            ".env.example",
            "aws/ec2-iam-policy.json",
            "aws/tick.service",
            "aws/nginx-tick.conf",
        )
        forbidden = (
            "aws_access_key_id",
            "aws_secret_access_key",
            "AKIA",
            "ASIA",
            "demo1234",
            "cineverse-3d-theatre-secret-2026",
        )
        for rel in files_to_check:
            src = (PROJECT_DIR / rel).read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(token, src, f"Unexpected secret/credential {token!r} in {rel}")

    def test_health_and_production_secret_guard(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "ok")

        os.environ["APP_ENV"] = "production"
        os.environ.pop("FLASK_SECRET_KEY", None)
        with self.assertRaises(RuntimeError):
            tick_app._resolve_secret_key()

        os.environ["FLASK_SECRET_KEY"] = "unit-test-prod-secret"
        self.assertEqual(tick_app._resolve_secret_key(), "unit-test-prod-secret")

    def test_setup_tables_separate_and_no_prod_demo_user(self):
        self.assertEqual(len(self.mock_ddb.tables), 0)
        created = setup_dynamodb.ensure_tables(client=self.mock_ddb)
        self.assertEqual(len(created), 6)
        setup_dynamodb.seed_catalog(resource=self.mock_ddb)
        self.assertEqual(len(self.mock_ddb.tables["tick_movies"].rows), 8)
        self.assertEqual(len(self.mock_ddb.tables["tick_theatres"].rows), 8)
        self.assertEqual(len(self.mock_ddb.tables["tick_showtimes"].rows), 48)
        self.assertEqual(len(self.mock_ddb.tables["tick_users"].rows), 0)

        os.environ["APP_ENV"] = "production"
        with self.assertRaises(RuntimeError):
            setup_dynamodb.seed_dev_only_data(resource=self.mock_ddb)

    def test_sns_delivers_only_to_confirmed_subscriber_email(self):
        setup_dynamodb.ensure_tables(client=self.mock_ddb)
        setup_dynamodb.seed_catalog(resource=self.mock_ddb)

        topic_arn = "arn:aws:sns:ap-south-1:123456789012:tick-booking-notifications"
        confirmed_subscriber = "demo-alerts@college.edu"
        checkout_customer_email = "student.buyer@example.com"

        broker = MockSNSTopicBroker(
            topic_arn=topic_arn,
            confirmed_subscribers=[confirmed_subscriber],
        )
        notifications.get_sns_client = lambda: broker
        os.environ["SNS_BOOKING_TOPIC_ARN"] = topic_arn
        os.environ["SNS_DEMO_SUBSCRIBER_EMAIL"] = confirmed_subscriber

        self.client.post(
            "/payment",
            data={"action": "review", "showtime_id": "43", "selected_seats": "A(0,1)|T(19,1)"},
            follow_redirects=True,
        )
        resp = self.client.post(
            "/payment",
            data={
                "action": "confirm_payment",
                "customer_name": "Student Buyer",
                "customer_email": checkout_customer_email,
                "payment_method": "UPI",
                "payment_pin": "1234",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Booked Ticket", resp.data)

        # Confirm the actual SNS email recipient is ONLY the confirmed subscriber
        delivered_recipients = [m["to"] for m in broker.delivered_emails]
        self.assertEqual(delivered_recipients, [confirmed_subscriber])
        self.assertNotIn(checkout_customer_email, delivered_recipients)

        delivered = broker.delivered_emails[0]
        self.assertLessEqual(len(delivered["subject"]), 100)
        self.assertIn("Train", delivered["subject"])
        self.assertIn("Nsr Theater", delivered["message"])
        self.assertIn(checkout_customer_email, delivered["message"])
        self.assertEqual(
            delivered["attributes"]["customer_email"]["StringValue"],
            checkout_customer_email,
        )

        # Confirm UI flash accurately states who received the SNS alert
        self.assertIn(
            f"SNS alert sent to confirmed topic subscriber ({confirmed_subscriber})".encode("utf-8"),
            resp.data,
        )

    def test_transactional_booking_and_sns_error_resilience(self):
        setup_dynamodb.ensure_tables(client=self.mock_ddb)
        setup_dynamodb.seed_catalog(resource=self.mock_ddb)

        # Even if SNS fails, DynamoDB TransactWriteItems booking still succeeds
        class FailingSNS:
            def publish(self, **kwargs):
                raise _client_error("AuthorizationError", "AccessDenied")

        notifications.get_sns_client = lambda: FailingSNS()
        os.environ["SNS_BOOKING_TOPIC_ARN"] = "arn:aws:sns:ap-south-1:123456789012:tick-booking-notifications"

        self.client.post(
            "/payment",
            data={"action": "review", "showtime_id": "43", "selected_seats": "B(1,3)"},
            follow_redirects=True,
        )
        ok = self.client.post(
            "/payment",
            data={
                "action": "confirm_payment",
                "customer_name": "Resilient Viewer",
                "customer_email": "viewer@example.com",
                "payment_method": "Card",
                "payment_pin": "4444",
            },
            follow_redirects=True,
        )
        self.assertEqual(ok.status_code, 200)
        self.assertIn("B(1,3)", self.client.get("/api/seats/43").get_json()["booked_seats"])

        # Double-booking the same seat is blocked atomically by TransactWriteItems
        with self.client.session_transaction() as sess:
            sess["pending_booking"] = {"showtime_id": 43, "seats": ["B(1,3)"]}
        dup = self.client.post(
            "/payment",
            data={
                "action": "confirm_payment",
                "customer_name": "Second Viewer",
                "customer_email": "second@example.com",
                "payment_method": "UPI",
                "payment_pin": "9999",
            },
            follow_redirects=True,
        )
        self.assertEqual(dup.status_code, 200)
        self.assertIn(b"just booked by another viewer", dup.data.lower())


if __name__ == "__main__":
    unittest.main()
