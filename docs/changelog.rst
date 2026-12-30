Changelog
=========

2.7.0 (unreleased)
------------------

.. note::

   This release introduces the first GenericSetup profile for
   senaite.jsonapi. Existing sites upgrading from 2.6.x must install
   the add-on once: go to `Site Setup` -> `Add-ons`, find
   *SENAITE JSONAPI* in the "Available add-ons" list, and click
   *Install*. The cookie and Basic auth paths keep working without
   the install; only the JWT authentication path needs the profile
   applied. Uninstalling from the same panel removes the PAS plugin
   and the per-user JWT signing secrets.

.. note::

   Create and update requests are now refused (HTTP 400) when a record
   holds a key that matches neither a field nor a `set<Name>` setter of
   the object (#116). Such keys used to be dropped silently, with a
   warning in the log, while the request reported success. Integrations
   that still send obsolete or misspelled field names, e.g. names a
   content type lost when it was migrated to Dexterity, must remove
   them from their payloads. The error names the offending key and
   suggests the closest field, e.g. "No field named 'Service' on
   AnalysisProfile. Did you mean 'services'?". Control keys such as
   `id`, `content_type` or `filename` are still ignored, names still
   served by a `set<Name>` setter keep working, and objects updated
   through a custom `IUpdate` adapter handle their payload themselves.

.. note::

   Create, update, delete, push and partition requests authenticated by a
   session cookie, the Plone one or the `token` cookie of the JSON Web
   Token, are now refused (HTTP 403) without the CSRF token (#122). Send it
   in the `X-CSRF-TOKEN` header, or in the `_authenticator` field of a
   form-encoded body.
   Integrations that log in through `/login` and send the cookie back must
   send the JSON Web Token in the `Authorization: Bearer` header instead,
   or use Basic auth. Requests without a session cookie are not affected.

- #122 Check the CSRF token of write requests authenticated by a cookie
- #120 Keep the signing secret of the first login with the CSRF protection on
- #119 Fix file fields not removable through the API and invalid base64 stored
- #113 Carry an error's status instead of applying it on construction
- #118 Set a file field through its field manager, not the raw mutator
- #117 Answer a refused field value with 400, not 500
- #116 Refuse a field name that is not a field
- #114 Support DX Decimal fields via a field manager
- #115 Fix single valued Dexterity UID references not settable
- #110 Fix /registry route failing on datetime registry values
- #108 Add introspection endpoints for types, schema and workflow
- #107 Validate only the submitted fields on update
- #109 Add a partition operation endpoint
- #106 Fix single-valued UID reference fields not settable through the JSON API
- #112 Allow updating the Laboratory through the API
- #105 Assemble worksheets (layout + QC analyses) through the API
- #104 Fix Analyses field ignoring a plain list of analysis service UIDs
- #103 Allow updating the setup configuration objects
- #102 Support DX Duration (Timedelta) fields via a field manager
- #101 Encode AT string field values to native str before validation
- #100 Normalize UID references through the field manager, not the setter
- #99 Report the reason when object creation fails
- #98 Accept REST verbs PUT/PATCH/DELETE on the action route
- #97 Extract create/update/delete helpers to api/mutation
- #96 Add typed exception subclasses for the JSON API error envelope
- #95 Extract serialization helpers to api/serialization
- #94 Extract registry and settings helpers to api/settings
- #93 Convert api module into a package and extract user helpers
- #92 Restrict /registry, /settings, /users to prevent info leaks
- #91 Add DataGridFieldManager to fix UID reference validation in DataGrid fields
- #90 Fix JWT authentication security issues
- #88 Add Bearer token (JWT) authentication via PAS plugin
- #89 Fix inherited schema fields missing for multi-schema Dexterity types
- #87 Inject additional analyses fields
- #85 Allow field projection
- #81 Support second-level precision on searches against DateIndex
- #83 Fetch multiple items by UID
- #80 Precise timestamp filtering and sorting for created/modified fields
- #79 Fix WrongType for UIDReferenceField
- #78 Enhance Users Resource with adapter-based info retrieval and filtering support
- #77 Include object version in JSON response
- #76 Support multiple IInfo adapters per content type
- #72 Fix logging issue for skipped fields with None-returning setters
- #73 Update setter method name generation in DexterityDataManager
- #69 Allow to pass in physical paths for create/update endpoints
- #68 Fix AT field validation


2.6.0 (2025-04-04)
------------------

- #66 Fix dexterity objects are not validated on creation
- #63 Compatibility with senaite.core#2584 (SampleType to DX)
- #61 Compatibility with senaite.core#2567 (AnalysisCategory to DX)
- #61 Compatibility with senaite.core#2471 (Department to DX)


2.5.0 (2024-01-03)
------------------

- #59 Fix search route for (multi-) portal type queries
- #58 Fix missing portal type in query
- #57 Fix search catalog for metadata lookup
- #56 Fix implicit imports for controlpanel mappings
- #54 Lookup mapped catalogs for CatalogBrains


2.4.0 (2023-03-10)
------------------

- #51 Handle no access to parent object gracefully


2.3.0 (2022-10-03)
------------------

- #49 Fix no error message is sent back for push consumer calls


2.2.0 (2022-06-10)
------------------

- #47 Use searchable text index converter from catalog API
- #46 Fix ZCTextIndex lookup for custom searchable text query


2.1.0 (2022-01-05)
------------------

- #43 Fix malformed API call


2.0.0 (2021-07-27)
------------------

- Version bump


2.0.0rc2 (2020-10-13)
---------------------

- #41 Added push endpoint for custom jobs


2.0.0rc1 (2020-08-05)
---------------------

- Compatibility with `senaite.core` 2.x


1.2.4 (unreleased)
------------------

- #41 Push endpoint for custom jobs


1.2.3 (2020-08-05)
------------------

- #40 Prevent the id of objects of being accidentally updated
- #40 Do not allow to update objects from setup folder
- #40 Do not allow to update objects from portal root
- #40 Fix upgrade does not work on post-only mode
- #40 Adapter for custom handling of `update` operation
- #37 Do not allow to create objects in setup folder
- #37 Do not allow to create objects in portal root
- #37 Adapter for custom handling of `create` operation
- #37 Make the creation operation to be portal_type-naive
- #35 Added `catalogs` route
- #34 Make senaite.jsonapi catalog-agnostic on searches


1.2.2 (2020-03-03)
------------------

- Missing package data


1.2.1 (2020-03-02)
------------------

- Fixed tests and updated build system


1.2.0 (2018-01-03)
------------------

**Added**

- Added `parent_path` to response data
- Allow custom methods as attributes in adapter

**Removed**

**Changed**

- Integration to SENAITE CORE
- License changed to GPLv2

**Fixed**

- #25 Null values are saved as 'NOW' in Date Time Fields
- Fixed Tests

**Security**


1.1.0 (2017-11-04)
------------------

- Merged PR https://github.com/collective/plone.jsonapi.routes/pull/90
- Get object by UID catalog


1.0.1 (2017-09-30)
------------------

- Fixed broken release (missing MANIFEST.in)


1.0.0 (2017-09-30)
------------------

- First release
