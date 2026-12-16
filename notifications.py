import logging
import os

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from database import get_aws_region

logger = logging.getLogger(__name__)


def get_sns_topic_arn() -> str | None:
    """Return configured SNS booking topic ARN, or None if not set."""
    val = os.environ.get("SNS_BOOKING_TOPIC_ARN", "").strip()
    return val or None


def get_sns_demo_subscriber_email() -> str | None:
    """
    Return the optional display label of the confirmed SNS topic subscriber email
    used for the demo (SNS delivers to confirmed topic subscribers, not arbitrary
    checkout email addresses).
    """
    val = os.environ.get("SNS_DEMO_SUBSCRIBER_EMAIL", "").strip()
    return val or None


def get_sns_endpoint_url() -> str | None:
    """Return optional SNS endpoint URL for local testing, else None."""
    val = os.environ.get("SNS_ENDPOINT_URL", "").strip()
    return val or None


def get_sns_client():
    """Return a boto3 SNS client using the default AWS credential chain (IAM role)."""
    kwargs = {"region_name": get_aws_region()}
    endpoint_url = get_sns_endpoint_url()
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
    return boto3.client("sns", **kwargs)


def send_booking_confirmation_email(booking: dict, showtime: dict | None = None) -> dict:
    """
    Publish a booking confirmation message to the configured Amazon SNS topic.

    Note: Amazon SNS delivers published messages only to confirmed subscribers of
    SNS_BOOKING_TOPIC_ARN. The `customer_email` MessageAttribute is metadata only
    and does not send a direct email to that address unless it is a confirmed
    subscriber on the topic.
    """
    topic_arn = get_sns_topic_arn()
    if not topic_arn:
        return {
            "sent": False,
            "delivery_mode": "sns_topic_subscribers",
            "reason": "SNS_BOOKING_TOPIC_ARN not configured",
        }

    st = showtime or {}
    booking_code = booking["booking_code"]
    movie_title = st.get("movie_title") or f"Showtime #{booking['showtime_id']}"
    theatre_name = st.get("theatre_name", "TICK Auditorium")
    screen_name = st.get("screen_name", "")
    show_date = st.get("show_date", "")
    show_time = st.get("show_time", "")
    subscriber_email = get_sns_demo_subscriber_email()

    raw_subject = f"TICK Booking Confirmed: {booking_code} - {movie_title}"
    subject = " ".join(raw_subject.split())[:100]

    venue_line = f"{theatre_name} ({screen_name})" if screen_name else theatre_name
    body_lines = [
        "TICK 3D Cinema — Booking Notification",
        "",
        f"Booking Code   : {booking_code}",
        f"Ticket Holder  : {booking['customer_name']}",
        f"Ticket Email   : {booking['customer_email']}",
        f"Movie          : {movie_title}",
        f"Theatre        : {venue_line}",
        f"Showtime       : {show_date} at {show_time}".strip(),
        f"Seats ({booking['seat_count']})      : {booking['seats_csv']}",
        f"Total Paid     : INR {booking['total_amount']:.2f} via {booking['payment_method']}",
        "",
        "Delivery Note  : Published to confirmed Amazon SNS topic subscribers.",
    ]

    try:
        resp = get_sns_client().publish(
            TopicArn=topic_arn,
            Subject=subject,
            Message="\n".join(body_lines),
            MessageAttributes={
                "customer_email": {
                    "DataType": "String",
                    "StringValue": booking["customer_email"],
                },
                "booking_code": {
                    "DataType": "String",
                    "StringValue": booking_code,
                },
            },
        )
        return {
            "sent": True,
            "message_id": resp.get("MessageId"),
            "topic_arn": topic_arn,
            "delivery_mode": "sns_topic_subscribers",
            "subscriber_email": subscriber_email,
            "customer_email": booking["customer_email"],
        }
    except (ClientError, BotoCoreError) as err:
        logger.warning("SNS booking notification failed for %s: %s", booking_code, err)
        return {
            "sent": False,
            "delivery_mode": "sns_topic_subscribers",
            "reason": str(err),
        }
