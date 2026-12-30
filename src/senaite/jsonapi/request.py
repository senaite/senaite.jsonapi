# -*- coding: utf-8 -*-
#
# This file is part of SENAITE.JSONAPI.
#
# SENAITE.JSONAPI is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free Software
# Foundation, version 2.
#
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE. See the GNU General Public License for more
# details.
#
# You should have received a copy of the GNU General Public License along with
# this program; if not, write to the Free Software Foundation, Inc., 51
# Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.
#
# Copyright 2017-2025 by it's authors.
# Some rights reserved, see README and LICENSE.

import json
import urlparse

import pkg_resources

from bika.lims import api as bika_api
from plone import api as ploneapi
from senaite.core.api.catalog import to_searchable_text_qs
from senaite.jsonapi import logger
from senaite.jsonapi import underscore as _
from senaite.jsonapi.config import JWT_COOKIE_ID
from senaite.jsonapi.config import JWT_HEADER_ID
from zope import interface
from zope.globalrequest import getRequest

try:
    pkg_resources.get_distribution('plone.protect')
    from plone.protect.interfaces import IDisableCSRFProtection
except (pkg_resources.DistributionNotFound, ImportError):
    HAS_PLONE_PROTECT = False
else:
    HAS_PLONE_PROTECT = True


# These values evaluate to True
TRUE_VALUES = ["y", "yes", "1", "true", True]

# Plugins of the Plone PAS that authenticate the user by a cookie
SESSION_PLUGINS = ("session", "credentials_cookie_auth")

# Name of the field that carries the CSRF token of plone.protect
CSRF_TOKEN_FIELD = "_authenticator"


def get_request():
    """ return the request object
    """
    return getRequest()


def disable_csrf_protection():
    """ disables the CSRF protection
        https://pypi.python.org/pypi/plone.protect
    """
    if not HAS_PLONE_PROTECT:
        logger.warn(
            "Can not disable CSRF protection – please install plone.protect"
        )
        return False
    request = get_request()
    interface.alsoProvides(request, IDisableCSRFProtection)
    return True


def get_session_cookie_names():
    """Returns the names of the cookies that authenticate the user: the one
    of the Plone session and the one of the JSON Web Token
    """
    names = set([JWT_COOKIE_ID])
    acl_users = bika_api.get_tool("acl_users")
    for plugin_id in SESSION_PLUGINS:
        plugin = acl_users._getOb(plugin_id, None)
        name = getattr(plugin, "cookie_name", None)
        if name:
            names.add(name)
    return names


def has_session_cookie():
    """Returns whether the request carries a cookie that authenticates the
    user. A browser sends its cookies with the requests to the site, also
    with those that a page on another site makes it send
    """
    request = get_request()
    names = get_session_cookie_names()
    return any(request.cookies.get(name) for name in names)


def has_token_header():
    """Returns whether the request carries a JSON Web Token in a header. A
    page on another site cannot make a browser send a header of its choice
    """
    request = get_request()
    # Zope consumes the Authorization header, but keeps its value
    auth = request._auth or ""  # noqa
    if auth[:7].lower() == "bearer ":
        return True
    return bool(request.getHeader(JWT_HEADER_ID))


def check_csrf_token():
    """Checks the CSRF token of a request that changes data, if a page on
    another site could have made a browser send it

    The request of a user authenticated by a session cookie must carry the
    token, in the `X-CSRF-TOKEN` header or in the `_authenticator` field of a
    form, as any other request that changes data in the site. A request
    without a session cookie, or with a JSON Web Token in a header, comes
    from an API client: the CSRF protection is disabled for it.

    :raises ForbiddenError: if the request has no valid CSRF token
    """
    if not HAS_PLONE_PROTECT:
        return disable_csrf_protection()

    if not has_session_cookie() or has_token_header():
        return disable_csrf_protection()

    # plone.protect does not check the requests of anonymous users either
    if ploneapi.user.is_anonymous():
        return disable_csrf_protection()

    request = get_request()
    authenticator = bika_api.get_view("authenticator", request=request)
    if not authenticator.verify():
        from senaite.jsonapi.exceptions import ForbiddenError
        raise ForbiddenError(
            "Missing or invalid CSRF token: a request authenticated by a "
            "session cookie must send the token in the X-CSRF-TOKEN header")
    return False


def get_form():
    """ return the request form dictionary
    """
    return get_request().form


def get_query_string():
    """ return the parsed query string
    """
    qs = get_request().get("QUERY_STRING")
    return dict(urlparse.parse_qsl(qs))


def get(key, default=None):
    """ return the key from the request
    """
    data = get_form() or get_query_string()
    return data.get(key, default)


def is_true(key, default=False):
    """ Check if the value is in TRUE_VALUES
    """
    value = get(key, default)
    if isinstance(value, list):
        value = value[0]
    if isinstance(value, bool):
        return value
    if value is default:
        return default
    return value.lower() in TRUE_VALUES


def get_cookie(key, default=None):
    """ return the key from the request
    """
    return get_request().cookies.get(key, default)


def get_complete(default=None):
    """ returns the 'complete' from the request
    """
    return is_true("complete", default)


def get_children(default=None):
    """ returns the 'children' from the request
    """
    return is_true("children", default)


def get_filedata(default=None):
    """ returns the 'filedata' from the request
    """
    return is_true('filedata')


def get_workflow(default=None):
    """ returns the 'workflow' from the request
    """
    return is_true("workflow", default)


def get_sharing(default=None):
    """ returns the 'sharing' from the request
    """
    return is_true("sharing", default)


def get_sort_limit():
    """ returns the 'sort_limit' from the request
    """
    limit = _.convert(get("sort_limit"), _.to_int)
    if (limit < 1):
        limit = None  # catalog raises IndexError if limit < 1
    return limit


def get_batch_size():
    """ returns the 'limit' from the request
    """
    return _.convert(get("limit"), _.to_int) or 25


def get_batch_start():
    """ returns the 'start' from the request
    """
    return _.convert(get("b_start"), _.to_int) or 0


def get_sort_on(allowed_indexes=None):
    """ returns the 'sort_on' from the request
    """
    sort_on = get("sort_on")
    if allowed_indexes and sort_on not in allowed_indexes:
        logger.warn("Index '{}' is not in allowed_indexes".format(sort_on))
        return None
    return sort_on


def get_sort_order():
    """ returns the 'sort_order' from the request
    """
    sort_order = get("sort_order", "ascending")
    if sort_order in ["ASC", "ascending", "a", "asc", "up", "high"]:
        return "ascending"
    if sort_order in ["DESC", "descending", "d", "desc", "down", "low"]:
        return "descending"
    return sort_order


def get_query():
    """ returns the 'query' from the request
    """
    qs = get("q", "")
    return to_searchable_text_qs(qs)


def get_path():
    """ returns the 'path' from the request
    """
    return get("path", "")


def get_depth():
    """ returns the 'depth' from the request
    """
    return _.convert(get("depth", 0), _.to_int)


def get_recent_created():
    """ returns the 'recent_created' from the request
    """
    return get("recent_created", None)


def get_recent_modified():
    """ returns the 'recent_modified' from the request
    """
    return get("recent_modified", None)


def get_created_since():
    """Returns the 'created_since' from the request
    """
    return get("created_since", None)


def get_modified_since():
    """Returns the `modified_since` from the request
    """
    return get("modified_since", None)


def get_uids():
    """Returns a list of UIDs from the 'uids' request parameter.

    Accepts a comma-separated string, e.g. ``?uids=uid1,uid2,uid3``.
    Returns an empty list when the parameter is absent or blank.
    """
    value = get("uids", "")
    if not value:
        return []
    return [v.strip() for v in value.split(",") if v.strip()]


def get_fields():
    """Returns the set of field names requested via the 'fields' parameter.

    Accepts a comma-separated string, e.g. ``?fields=uid,id,title``.
    Returns an empty set when the parameter is absent or blank.
    An empty set means no projection is applied and the full object is
    returned (unchanged behaviour).
    """
    value = get("fields", "")
    if not value:
        return set()
    return set(v.strip() for v in value.split(",") if v.strip())


def get_request_data():
    """ extract and convert the json data from the request

    returns a list of dictionaries
    """
    request = get_request()
    data = request.get("BODY", "{}")
    if not is_json_deserializable(data):
        from senaite.jsonapi.exceptions import BadRequestError
        raise BadRequestError(
            "Request Data is not JSON deserializable – Check JSON Syntax!")
    out_data = json.loads(data)

    # When using requests.post, the data is stored as a dict in request.form
    out_data.update(request.form)

    # The CSRF token is not data
    out_data.pop(CSRF_TOKEN_FIELD, None)

    out_data = _.convert(out_data, _.to_list)
    return out_data


def get_json():
    """ get the request json payload
    """
    data = get_request_data().pop()
    return data or dict()


def get_json_key(key, default=None):
    """ return the key from the json payload
    """
    return get_json().get(key, default)


def set_json_item(key, value):
    """ manipulate json data on the fly
    """
    data = get_json()
    data[key] = value

    request = get_request()
    request["BODY"] = json.dumps(data)


def is_json_deserializable(thing):
    """Checks if the given thing can be deserialized from JSON

    :param thing: The object to check if it can be serialized
    :type thing: arbitrary object
    :returns: True if it can be JSON deserialized
    :rtype: bool
    """
    try:
        json.loads(thing)
        return True
    except (ValueError):
        return False
