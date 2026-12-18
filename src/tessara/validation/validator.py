"""Validation of parameters and parameter sets.

Individual rules can validate values in isolation. The ``Validator`` class is a
higher-level component that aggregates the outcomes of multiple rules.
"""

from dataclasses import dataclass
from itertools import product
from typing import Any, List, Dict, Optional
from collections.abc import Iterable, Iterator, Mapping

from tessara.validation.rules import Rule
from tessara.core.errors.validation import GlobalValidationError, ValidationError, CheckError
from tessara.core.parameters import ParameterSet, ParamGrid
from tessara.core.types import Targets
from tessara.handling.tree import ParameterTree

Values = List[Any] | Dict[str, Any]
"""Type alias for values to validate against a rule, retrieved from the target names."""


RuleSelection = Iterable[Rule[Any] | type[Rule[Any]]]
"""Type alias for a choice of rules, each designated by its type or by itself."""


# --- Event Tacking --------------------------------------------------------------------------------


@dataclass
class ReportEntry:
    """Representation of a single validation report entry."""

    rule: str
    """Name of the rule that was checked."""

    targets: Targets
    """Parameter(s) to validate, by their names in the ParameterSet instance."""

    success: Optional[bool] = None
    """Outcome of the validation process. ``True`` if the check passed,
    ``False`` if it failed, ``None`` if it could not complete."""

    message: str = ""
    """Error message if the validation failed."""


class ValidationRecorder:
    """
    Handle validation reports and error aggregation separately from validation execution.

    See Also
    --------
    ReportEntry
        Representation of a single validation report entry.
    ValidationError
        Base class for all validation errors.
    Rule.get_error
        Method to generate the output of a rule check.
    """

    SUCCESS_FLAG = "PASSED"

    def __init__(self) -> None:
        self.report: List[ReportEntry] = []
        self.errors: List[ValidationError] = []

    def record(
        self,
        rule: Rule[Any],
        targets: Targets,
        error: Optional[ValidationError | CheckError] = None,
    ) -> None:
        """
        Register a validation check in the report.

        Arguments
        ---------
        rule : Rule
            Rule instance that was checked.
        targets : Targets
            Parameter names involved in the check.
        error : ValidationError | CheckError | None
            Error object if the validation check failed.
            If None, the check passed successfully.
        """
        if error is not None:
            self.errors.append(error)  # collect error
            message = error.message  # get message from error
        else:
            message = self.SUCCESS_FLAG  # default message if no error
        self.report.append(ReportEntry(rule.__class__.__name__, targets, error is None, message))

    def get_report(self) -> List[ReportEntry]:
        """Retrieve the complete validation report.

        Returns
        -------
        List[ReportEntry]
            All recorded report entries.
        """
        return self.report

    def get_errors(self) -> List[ValidationError]:
        """Retrieve only errors.

        Returns
        -------
        List[ValidationError]
            All collected validation errors.
        """
        return self.errors

    def has_errors(self) -> bool:
        """Signal if any errors occurred.

        Returns
        -------
        bool
            ``True`` if at least one error was recorded.
        """
        return bool(self.errors)


# --- Validation Process ---------------------------------------------------------------------------


class Checker:
    """
    Specifies and performs a single validation check on a ParameterSet.

    This layer serves to standardize the inputs and outputs of the validation process, so that they
    do not depend on the type of rule being checked (parameter-specific or relational).

    Parameters
    ----------
    rule : Rule
        Rule to apply.
    targets : Targets
        Parameter names involved in the check.
    """

    ARGS_MODE = "args"
    KWARGS_MODE = "kwargs"

    def __init__(self, rule: Rule[Any], targets: Targets) -> None:
        self.rule = rule
        self.targets: dict[str, str] | tuple[str, ...]
        if isinstance(targets, Mapping):
            self.argument_mode = self.KWARGS_MODE
            self.targets = dict(targets)
        elif isinstance(targets, Iterable):
            self.argument_mode = self.ARGS_MODE
            self.targets = tuple(targets)
        else:
            raise TypeError(
                f"Expected targets to be Iterable or Mapping, got {type(targets).__name__}."
            )

    def bind_targets(self, params: ParameterSet) -> Values:
        """
        Retrieve target values from the ParameterSet instance.

        Arguments
        ---------
        params : ParameterSet
            Set of parameters to validate, containing Param instances named as the targets.

        Returns
        -------
        Values
            Values of the parameters to validate, depending on the type of the targets.
            If the target are specified in a list of parameter names, the method returns a list of
            values in the same order.
            If the targets are specified in a dictionary, the method returns a dictionary of values
            with the same keys.
            The value of a grid is the list of its sweep values.
        """
        tree = ParameterTree(params)
        return self._arrange(tree.get_value(name) for name in self.targets)

    def _arrange(self, values: Iterable[Any]) -> Values:
        """Give the values of the targets the form of the arguments of the rule.

        Arguments
        ---------
        values : Iterable[Any]
            One value per target, in the order of the targets.

        Returns
        -------
        Values
            Values by argument name in `kwargs` mode, in a list in `args` mode.
        """
        if isinstance(self.targets, dict):  # `kwargs` mode
            return dict(zip(self.targets.values(), values))
        return list(values)  # `args` mode

    def _iter_bindings(self, params: ParameterSet) -> Iterator[Values]:
        """Bind the targets once per combination of the sweep values of the targeted grids.

        Arguments
        ---------
        params : ParameterSet
            Set of parameters to validate.

        Yields
        ------
        Values
            Arguments of the rule. Without a grid among the targets, there is one binding.
        """
        tree = ParameterTree(params)
        candidates: List[Iterable[Any]] = []
        for name in self.targets:
            node = tree.get_node(name)
            if isinstance(node, ParamGrid):
                candidates.append(node.iter_values())
            else:
                candidates.append([tree.get_value(name)])
        for values in product(*candidates):
            yield self._arrange(values)

    def check(self, params: ParameterSet) -> ValidationError | None:
        """
        Perform a single check of input values against a rule.

        A grid stands for several parameters, so the rule has to hold for each of its sweep values,
        or for each combination if the rule targets several grids.

        Arguments
        ---------
        params : ParameterSet
            Set of parameters to validate, containing Param instances named as the targets.

        Returns
        -------
        error : ValidationError | None
            If the check fails, it provides an error summarizing the first failure.
            If the check passes, it returns None.

        See Also
        --------
        Rule.get_error
            Method to generate the output of a rule check.
        """
        for values in self._iter_bindings(params):
            error: Exception | None  # a rule that only follows the protocol returns any exception
            if isinstance(values, dict):  # `kwargs` mode
                error = self.rule.get_error(**values)
            else:  # `args` mode
                error = self.rule.get_error(*values)
            if error is not None:
                return ValidationError.from_exception(error)
        return None


class Validator:
    """
    Validate input values against a set of rules.

    Input values are fixed while several rules can be checked against them.

    Parameters
    ----------
    params : ParameterSet
        Set of parameters to validate.
    strict : bool, default False
        When ``True``, raise ``GlobalValidationError`` on any failure.

    See Also
    --------
    ParameterSet
        Set of parameters to validate, with individual rules and relationships.
    Param
        Single parameter to validate, nested in a ParameterSet instance.
    Rule
        Base class for validation rules to apply.
    ValidationError
        Base class for all validation errors.
    Checker
        Specification and executor for a single validation check.
    """

    def __init__(self, params: ParameterSet, strict: bool = False) -> None:
        self.params = params
        self.strict = strict
        self.recorder = ValidationRecorder()
        self.checks: List[Checker] = []

    def init_checks(self) -> List[Checker]:
        """
        Determine all the checks to perform on the parameters during a new validation process.

        Checks are dynamically generated based on the rules associated with the parameters:

        1. Check type and constraints of individual parameters (parameter-specific rules).
        2. Check relationships between parameters (global rules).

        Both steps apply to each nested set at its place among the parameters. Their targets are the
        dotted paths of the nested parameters.

        Returns
        -------
        List[Checker]
            Checks to perform on the parameters, before any filtering.
        """
        return list(self._iter_checks(self.params))

    def _iter_checks(self, params: ParameterSet, prefix: str = "") -> Iterator[Checker]:
        """Generate the checks of a set and of its nested sets.

        Arguments
        ---------
        params : ParameterSet
            Set to traverse.
        prefix : str, optional
            Path of the set, closed by a dot. It is empty for the root.

        Yields
        ------
        Checker
            Check of one rule.
        """
        # A parameter admits each object that follows the protocol of the rules, whereas `Checker`
        # names their base class.
        for name, node in params.items():
            path = f"{prefix}{name}"
            if isinstance(node, ParameterSet):
                yield from self._iter_checks(node, f"{path}.")
                continue
            param = node.param if isinstance(node, ParamGrid) else node
            for rule in param.rules:  # one check per rule for each parameter
                yield Checker(rule, targets=[path])  # type: ignore[arg-type]
        for relation, targets in params.relation_rules:  # all global rules in the set
            paths: Targets
            if isinstance(targets, Mapping):
                paths = {f"{prefix}{name}": alias for name, alias in targets.items()}
            else:
                paths = [f"{prefix}{name}" for name in targets]
            yield Checker(relation, paths)  # type: ignore[arg-type]

    @staticmethod
    def _apply(checks: List[Checker], selection: RuleSelection, keep: bool) -> List[Checker]:
        """Keep or remove the checks of the selected rules.

        Arguments
        ---------
        checks : List[Checker]
            Checks to filter.
        selection : RuleSelection
            Types of rules, which include their subclasses, or rules.
        keep : bool
            Whether to keep the checks of the selected rules, instead of removing them.

        Returns
        -------
        List[Checker]
            Filtered checks.
        """
        items = list(selection)  # each check reads the whole selection
        types = tuple(item for item in items if isinstance(item, type))
        return [chk for chk in checks if (isinstance(chk.rule, types) or chk.rule in items) is keep]

    # `filter` is a public name of the validator.
    @staticmethod
    def filter(  # pylint: disable=disallowed-name
        checks: List[Checker],
        include_only: Optional[RuleSelection] = None,
        exclude: Optional[RuleSelection] = None,
    ) -> List[Checker]:
        """
        Filter the checks to perform on the parameters based on the rule type.

        Arguments
        ---------
        checks : List[Checker]
            Checks to filter based on the rule type.
        include_only : Iterable[type[Rule] | Rule]
            Rule types to include exclusively in the checks, such as ``TypeRule``, or rules
            themselves. It takes precedence over the ``exclude`` argument if both are provided.
        exclude : Iterable[type[Rule] | Rule]
            Rule types, or rules, to exclude from the checks, if the ``include_only`` argument is
            not provided.

        Returns
        -------
        List[Checker]
            Filtered checks.
        """
        if include_only:
            return Validator._apply(checks, include_only, keep=True)
        if exclude:
            return Validator._apply(checks, exclude, keep=False)
        return checks

    def validate(
        self,
        include_only: Optional[RuleSelection] = None,
        exclude: Optional[RuleSelection] = None,
    ) -> bool:
        """
        Execute the full validation process over a set of parameters and rules.

        1. Reset the report to start a new validation process on new values.
        2. Iterate over the checks to perform.
        3. Retrieve the target values from the ParameterSet instance.
        4. Execute the rule on the target values and catch the outcome.
        5. Aggregate the outcomes of the rules in the report and the error stack.
        6. Determine the global validation status (True if all rules passed).

        Parameters
        ----------
        include_only : Iterable[type[Rule] | Rule], optional
            Rule types, or rules, to include exclusively.
        exclude : Iterable[type[Rule] | Rule], optional
            Rule types, or rules, to exclude.

        Returns
        -------
        bool
            True if all rules pass, False otherwise.

        Raises
        ------
        GlobalValidationError
            If strict mode is enabled and any rule fails.
        """
        # Start a new validation process
        self.recorder.report.clear()
        self.recorder.errors.clear()
        checks = self.init_checks()
        if include_only or exclude:
            checks = self.filter(checks, include_only, exclude)
        self.checks = checks
        # Iterate over the checks
        for chk in checks:
            rule, targets = chk.rule, chk.targets
            try:  # catch rule outcomes
                error = chk.check(self.params)  # ValidationError or None
            # A rule runs the code of its author, so any error is recorded as a failed execution.
            except Exception as exc:  # pylint: disable=broad-exception-caught
                error = CheckError(exc)
            # Record the outcome of the check
            self.recorder.record(rule, targets, error)
        valid = not self.recorder.has_errors()
        if self.strict and not valid:
            raise GlobalValidationError(self.recorder.get_errors())
        return valid
