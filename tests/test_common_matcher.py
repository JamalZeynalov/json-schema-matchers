import pytest
from hamcrest import all_of, assert_that, contains_string, has_length, is_not

from json_schema_matchers.common_matcher import MatchesJsonSchema, matches_json_schema

USER = {
    "title": "Single User Info",
    "type": "object",
    "properties": {
        "first_name": {"type": "string", "minLength": 3},
        "last_name": {"type": "string", "minLength": 3},
        "phone_number": {"type": "number"},
    },
    "required": ["first_name", "last_name"],
}
USERS = {"title": "All Users Info", "type": "array", "items": USER}

JOHN = {"first_name": "John", "last_name": "Johnson", "phone_number": 123456789}
JIM = {"first_name": "Jim", "last_name": "Jefferson"}


def failure(instance, matcher) -> str:
    with pytest.raises(AssertionError) as error:
        assert_that(instance, matcher)
    return str(error.value)


# ---------------------------------------------------------------- matching


def test_valid_object_and_array():
    assert_that(JOHN, matches_json_schema(USER))
    assert_that(JIM, matches_json_schema(USER))
    assert_that([JOHN, JIM], matches_json_schema(USERS))
    assert_that([], matches_json_schema(USERS))


def test_factory_returns_the_matcher():
    assert isinstance(matches_json_schema(USER), MatchesJsonSchema)


@pytest.mark.parametrize("instance", [
    {"first_name": "John"},  # required property missing
    {"first_name": "Jo", "last_name": "Johnson"},  # too short
    {"first_name": "John", "last_name": "Johnson", "phone_number": "123"},  # wrong type
    [JOHN],  # array instead of object
    None,
])
def test_invalid_instances_do_not_match(instance):
    assert not matches_json_schema(USER).matches(instance)


def test_works_with_other_hamcrest_matchers():
    assert_that({"first_name": "Jo"}, is_not(matches_json_schema(USER)))
    assert_that([JOHN, JIM], all_of(has_length(2), matches_json_schema(USERS)))


def test_refs_inside_the_schema():
    schema = {
        "definitions": {"user": USER},
        "type": "array",
        "items": {"$ref": "#/definitions/user"},
    }
    assert_that([JOHN, JIM], matches_json_schema(schema))
    assert not matches_json_schema(schema).matches([{"first_name": "Jo"}])


# ---------------------------------------------------------------- failure message


def test_failure_message_lists_every_mismatch():
    message = failure(
        [{"first_name": "John", "last_name": "Johnson", "phone_number": "123456789"},
         {"first_name": None, "last_name": "Je"}],
        matches_json_schema(USERS),
    )
    assert_that(message, all_of(
        contains_string('JSON object should match schema "All Users Info"'),
        contains_string("mismatches occurred"),
        contains_string("'123456789' is not of type 'number'"),
        contains_string("'Je' is too short"),
        contains_string("None is not of type 'string'"),
    ))
    assert message.count("------------") == 3


def test_failure_message_without_a_schema_title():
    message = failure({}, matches_json_schema({"type": "object", "required": ["id"]}))
    assert "JSON object should match schema\n" in message
    assert "'id' is a required property" in message


def test_reused_matcher_reports_only_its_last_mismatches():
    matcher = matches_json_schema(USER)
    failure({"first_name": "Jo", "last_name": "Johnson"}, matcher)
    message = failure({"first_name": "John", "last_name": "Jo"}, matcher)
    assert "'Jo' is too short" in message
    assert message.count("------------") == 1


# ---------------------------------------------------------------- invalid schema


@pytest.mark.parametrize("schema", [
    {"type": "strin"},  # unknown type
    {"items": {"$ref": "#/definitions/missing"}},  # broken reference
    {"type": "object", "minProperties": "two"},  # wrong keyword value
])
def test_invalid_schema_raises_a_readable_error(schema):
    with pytest.raises(Exception, match="Schema is invalid"):
        matches_json_schema(schema).matches([{"a": 1}])
