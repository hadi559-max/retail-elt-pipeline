import boto3
import pytest
from moto import mock_aws

from pipeline.storage import LocalStore, S3Store


def test_local_store_round_trip(tmp_path):
    s = LocalStore(tmp_path)
    s.put_bytes("raw/a/b.txt", b"hello")
    assert s.exists("raw/a/b.txt")
    assert s.get_bytes("raw/a/b.txt") == b"hello"
    assert list(s.list_keys("raw/")) == ["raw/a/b.txt"]
    assert list(s.list_keys("landing/")) == []


def test_local_store_rejects_keys_outside_root(tmp_path):
    with pytest.raises(ValueError):
        LocalStore(tmp_path).put_bytes("../escape.txt", b"x")


@mock_aws
def test_s3_store_round_trip():
    client = boto3.client("s3", region_name="us-east-1")
    client.create_bucket(Bucket="lake")
    s = S3Store("lake", client=client)
    s.put_bytes("landing/erp/products.csv", b"sku\nBV-IMM-001\n")
    assert s.exists("landing/erp/products.csv")
    assert not s.exists("landing/erp/missing.csv")
    assert s.get_bytes("landing/erp/products.csv").startswith(b"sku")
    assert list(s.list_keys("landing/")) == ["landing/erp/products.csv"]
