"""Flask application for S3 viewer"""

import json

import humanize
from flask import Flask, jsonify, render_template

from .s3_client import get_s3_client

app = Flask(__name__)
s3_client = get_s3_client()


@app.route("/")
def index():
    """Render the main viewer page"""
    return render_template("index.html")


@app.route("/api/buckets")
def get_buckets():
    """Get list of all S3 buckets with metadata

    Returns:
        JSON response with bucket list or error
    """
    try:
        response = s3_client.list_buckets()
        buckets = []

        for bucket in response["Buckets"]:
            # Get bucket stats
            try:
                objects = s3_client.list_objects_v2(Bucket=bucket["Name"])
                object_count = objects.get("KeyCount", 0)

                # Calculate total size
                total_size = 0
                if "Contents" in objects:
                    total_size = sum(obj["Size"] for obj in objects["Contents"])

                buckets.append(
                    {
                        "name": bucket["Name"],
                        "created": bucket["CreationDate"].strftime("%Y-%m-%d %H:%M"),
                        "object_count": object_count,
                        "size_bytes": total_size,
                        "size_human": humanize.naturalsize(total_size),
                    }
                )
            except Exception:
                buckets.append(
                    {
                        "name": bucket["Name"],
                        "created": bucket["CreationDate"].strftime("%Y-%m-%d %H:%M"),
                        "object_count": 0,
                        "size_bytes": 0,
                        "size_human": "0 B",
                    }
                )

        return jsonify({"buckets": buckets})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/bucket/<bucket_name>")
def get_bucket_contents(bucket_name):
    """Get contents of a specific bucket

    Args:
        bucket_name: Name of the S3 bucket

    Returns:
        JSON response with object list or error
    """
    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        pages = paginator.paginate(Bucket=bucket_name)

        objects = []
        total_size = 0

        for page in pages:
            if "Contents" in page:
                for obj in page["Contents"]:
                    objects.append(
                        {
                            "key": obj["Key"],
                            "size": obj["Size"],
                            "size_human": humanize.naturalsize(obj["Size"]),
                            "last_modified": obj["LastModified"].strftime("%Y-%m-%d %H:%M:%S"),
                            "etag": obj["ETag"],
                        }
                    )
                    total_size += obj["Size"]

        # Limit to first 1000 objects for UI performance
        objects = objects[:1000]

        return jsonify(
            {
                "bucket": bucket_name,
                "objects": objects,
                "total_objects": len(objects),
                "total_size": total_size,
                "total_size_human": humanize.naturalsize(total_size),
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/preview/<bucket_name>/<path:key>")
def preview_file(bucket_name, key):
    """Preview file contents from S3

    Args:
        bucket_name: Name of the S3 bucket
        key: Object key to preview

    Returns:
        JSON response with file content or error
    """
    try:
        # Get the object
        response = s3_client.get_object(Bucket=bucket_name, Key=key)
        content = response["Body"].read()

        # Try to parse as JSON
        try:
            json_content = json.loads(content)
            return jsonify({"content": json_content, "type": "json"})
        except (json.JSONDecodeError, UnicodeDecodeError):
            # Return as text if not JSON
            return jsonify({"content": content.decode("utf-8"), "type": "text"})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


def run_app():
    """Run the Flask application"""
    from localstack_demo.config import get_config

    config = get_config().viewer

    print("Starting LocalStack S3 Viewer...")
    print(f"Open your browser to: http://{config.host}:{config.port}")
    print("Press Ctrl+C to stop")

    app.run(host=config.host, port=config.port, debug=config.debug)
