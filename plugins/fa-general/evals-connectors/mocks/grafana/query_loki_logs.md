{
  "data": [
    {
      "timestamp": "1798534900000000000",
      "line": "level=error status=500 method=POST path=/checkout msg=\"unhandled exception\"\nTraceback (most recent call last):\n  File \"/app/src/api.py\", line 11, in post_checkout\n    return 200, {\"id\": order[\"id\"], \"total\": total(order)}\n  File \"/app/src/pricing.py\", line 10, in total\n    discount = order[\"discount\"]\nKeyError: 'discount'",
      "labels": {
        "app": "checkout",
        "env": "prod"
      }
    },
    {
      "timestamp": "1798534632000000000",
      "line": "level=error status=500 method=POST path=/checkout msg=\"unhandled exception\"\nTraceback (most recent call last):\n  File \"/app/src/api.py\", line 11, in post_checkout\n    return 200, {\"id\": order[\"id\"], \"total\": total(order)}\n  File \"/app/src/pricing.py\", line 10, in total\n    discount = order[\"discount\"]\nKeyError: 'discount'",
      "labels": {
        "app": "checkout",
        "env": "prod"
      }
    }
  ]
}
