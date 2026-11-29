import os
import tempfile

# keep tests deterministic: ONDC offers and the recorded real fixtures stay out of them
os.environ["ONDC_CATALOG"] = "/nonexistent/on_search.json"
os.environ["STOREFRONT_FIXTURES"] = tempfile.mkdtemp()
os.environ["GEO_PROVIDER"] = "mock"
