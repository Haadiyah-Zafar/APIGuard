import unittest
from apiguard.spec import inventory


class SpecificationTests(unittest.TestCase):
    def test_effective_auth_and_pointer(self):
        doc = {"openapi": "3.1.1", "security": [{"bearer": []}],
               "paths": {"/items": {"$ref": "#/components/pathItems/items"}},
               "components": {"pathItems": {"items": {
                   "get": {}, "post": {"security": []}, "put": {"security": [{}, {"key": []}]}
               }}}}
        self.assertEqual(inventory(doc), {"GET /items": "required", "POST /items": "public",
                                          "PUT /items": "optional"})

    def test_invalid_and_external_refs(self):
        for item in ({"$ref": "https://example.invalid/schema"}, {"$ref": "#/paths/~1x"},
                     {"get": {"security": "token"}}, {"get": None}):
            with self.subTest(item=item), self.assertRaises(ValueError):
                inventory({"openapi": "3.0.3", "paths": {"/x": item}})
