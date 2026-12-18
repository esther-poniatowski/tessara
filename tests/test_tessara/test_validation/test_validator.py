"""
test_tessara.test_validation.test_validator
===========================================

Tests for the validation of nested sets, of grids and of the errors that rules return.

See Also
--------
tessara.validation.validator
"""

from typing import Any

import pytest

from tessara.core.errors.validation import (
    GlobalValidationError,
    RangeValidationError,
    ValidationError,
)
from tessara.core.parameters import Param, ParamGrid, ParameterSet
from tessara.validation.rules import MultiValueRule, RangeRule, TypeRule
from tessara.validation.validator import Validator


class EvenRule:
    """Rule that follows the protocol of the rules and returns a built-in exception."""

    def check(self, value: Any) -> bool:
        """Accept an even number."""
        return value % 2 == 0

    def get_error(self, value: Any) -> Exception | None:
        """Return a `ValueError`, which the protocol admits."""
        return None if self.check(value) else ValueError(f"{value} is odd")


def below(low: float, high: float) -> bool:
    """Compare two parameters."""
    return low < high


# --- Nested sets ----------------------------------------------------------------------------------


def test_validate_reaches_the_parameters_of_a_nested_set() -> None:
    """The rules of a nested parameter are checked, and the report names its dotted path."""
    params = ParameterSet(
        epochs=Param(default=10, rules=[TypeRule(int)]),
        model=ParameterSet(optimizer=ParameterSet(lr=Param(default=2.0, rules=[RangeRule(lt=1)]))),
    )
    validator = Validator(params)

    assert validator.validate() is False
    report = [(entry.targets, entry.success) for entry in validator.recorder.get_report()]
    assert report == [(("epochs",), True), (("model.optimizer.lr",), False)]
    assert isinstance(validator.recorder.get_errors()[0], RangeValidationError)

    params.set("model.optimizer.lr", 0.1)
    assert validator.validate() is True


@pytest.mark.parametrize("targets", [["low", "high"], {"low": "low", "high": "high"}])
def test_validate_checks_the_relations_of_a_nested_set(targets: Any) -> None:
    """The targets of a nested relation are the parameters of the nested set."""
    nested = ParameterSet(low=Param(default=1), high=Param(default=2))
    nested.register_relation_rule(MultiValueRule(below), targets)
    params = ParameterSet(low=Param(default=5), bounds=nested)

    assert Validator(params).validate() is True
    nested.set("low", 3)
    assert Validator(params).validate() is False


# --- Grids ----------------------------------------------------------------------------------------


def test_validate_checks_each_value_of_a_grid() -> None:
    """A rule of the underlying parameter holds for a grid when it holds for every value."""
    grid = ParamGrid(Param(rules=[TypeRule(int), RangeRule(le=3)]), sweep_values=[1, 2, 3])
    params = ParameterSet(batch=grid)

    assert Validator(params).validate() is True
    grid.sweep_values = [1, 4, 5]
    validator = Validator(params)
    assert validator.validate() is False
    report = [(entry.rule, entry.success) for entry in validator.recorder.get_report()]
    assert report == [("TypeRule", True), ("RangeRule", False)]
    assert "Value 4" in validator.recorder.get_errors()[0].message


def test_validate_checks_a_relation_on_each_value_of_a_grid() -> None:
    """A relation on a grid receives one value at a time, as in each generated set."""
    params = ParameterSet(
        low=ParamGrid(Param(), sweep_values=[1, 2]),
        high=ParamGrid(Param(), sweep_values=[3, 4]),
    )
    params.register_relation_rule(MultiValueRule(below), ["low", "high"])

    assert Validator(params).validate() is True
    params.data["low"].sweep_values = [1, 3]
    assert Validator(params).validate() is False


def test_validate_accepts_a_parameter_whose_value_is_a_list() -> None:
    """The value of an ordinary parameter is checked whole, even if it is a list."""
    params = ParameterSet(layers=Param(default=[1, 2], rules=[TypeRule(list)]))
    assert Validator(params).validate() is True


# --- Errors that are not validation errors --------------------------------------------------------


def test_validate_records_a_built_in_exception() -> None:
    """A rule may return any exception, recorded as a validation error with its message."""
    params = ParameterSet(size=Param(default=3, rules=[EvenRule()]))
    validator = Validator(params)

    assert validator.validate() is False
    error = validator.recorder.get_errors()[0]
    assert isinstance(error, ValidationError)
    assert error.message == "3 is odd"
    assert isinstance(error.__cause__, ValueError)
    with pytest.raises(GlobalValidationError, match="3 is odd"):
        Validator(params, strict=True).validate()


def test_strict_assignment_raises_a_validation_error() -> None:
    """The strict assignment raises the documented type for any rule of the protocol."""
    param = Param(default=2, rules=[EvenRule()])
    with pytest.raises(ValidationError, match="3 is odd"):
        param.set(3, strict=True)
    assert param.get() == 2


# --- Registration of relations --------------------------------------------------------------------


def test_relation_targets_from_a_generator() -> None:
    """The check of the names does not consume the generator of the targets."""
    params = ParameterSet(low=Param(default=3), high=Param(default=2))
    params.register_relation_rule(MultiValueRule(below), (name for name in ["low", "high"]))

    validator = Validator(params)
    assert validator.validate() is False
    assert validator.recorder.get_report()[0].targets == ("low", "high")
    assert Validator(params.copy()).validate() is False


@pytest.mark.parametrize("targets", [["low", "high"], {"low": "low", "high": "high"}])
def test_relation_targets_are_independent_of_the_argument(targets: Any) -> None:
    """A later change of the argument does not change the targets, whose names are checked."""
    params = ParameterSet(low=Param(default=1), high=Param(default=2))
    params.register_relation_rule(MultiValueRule(below), targets)
    targets.clear()
    assert Validator(params).validate() is True


# --- Selection of the rules -----------------------------------------------------------------------


@pytest.fixture(name="mixed")
def fixture_mixed() -> Validator:
    """Validator of a parameter that satisfies its `TypeRule` and fails its `RangeRule`."""
    return Validator(ParameterSet(size=Param(default=5, rules=[TypeRule(int), RangeRule(le=3)])))


def checked(validator: Validator) -> list[str]:
    """Return the names of the rules that the last validation checked."""
    return [entry.rule for entry in validator.recorder.get_report()]


@pytest.mark.parametrize("wrap", [list, iter], ids=["list", "iterator"])
def test_validate_selects_rules_by_type(mixed: Validator, wrap: Any) -> None:
    """`include_only` and `exclude` take types of rules, from any iterable."""
    assert mixed.validate(include_only=wrap([RangeRule])) is False
    assert checked(mixed) == ["RangeRule"]
    assert mixed.validate(include_only=wrap([TypeRule])) is True
    assert checked(mixed) == ["TypeRule"]
    assert mixed.validate(exclude=wrap([RangeRule])) is True
    assert checked(mixed) == ["TypeRule"]


@pytest.mark.parametrize("wrap", [list, iter], ids=["list", "iterator"])
def test_validate_selects_rules_by_instance(mixed: Validator, wrap: Any) -> None:
    """`include_only` and `exclude` also take the rules themselves."""
    type_rule, range_rule = mixed.params.data["size"].rules
    mixed.validate(include_only=wrap([range_rule]))
    assert checked(mixed) == ["RangeRule"]
    mixed.validate(exclude=wrap([range_rule]))
    assert checked(mixed) == ["TypeRule"]
    mixed.validate(include_only=wrap([type_rule, range_rule]))
    assert checked(mixed) == ["TypeRule", "RangeRule"]
