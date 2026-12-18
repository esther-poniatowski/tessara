# Changelog

All notable changes to **tessara** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- `tessara -v` and `tessara --version` print the version and exit with status 0, as the
  command-line conventions of the workspace require; they previously stopped on a missing
  command with status 2.
- The error of a `PatternRule` states the regular expression, as documented, in its message and in
  its attribute `pattern`. Both held the compiled object, displayed as `re.compile(...)`.
- `Validator.validate` checks the parameters and the relations of nested sets, and each sweep value of
  a `ParamGrid`. It stopped with an `AttributeError` on a set holding either.
- The validation accepts a rule that follows `RuleProtocol` and returns an exception other than a
  `ValidationError`, as the protocol admits. The recording of its error stopped with an
  `AttributeError`.
- **Breaking:** `Param.set(strict=True)` and `Param.validate_value` raise a `ValidationError`, as
  documented, when such a rule fails. They raised the exception of the rule, which is now the cause of
  the error.
- **Breaking:** `load_yaml` and `ParamAssigner.from_yaml` raise a `TypeError` that names the file when
  it holds a list instead of a mapping. `load_yaml` returned the list, or an empty dictionary for an
  empty list.
- `ParameterSet.get` and `ParameterSet.get_value` raise the documented `UnknownParameterError` for a
  nested set or a grid, and `ParameterSet.register_rule` for a nested set, instead of a `TypeError` or
  an `AttributeError`.
- A sweep, and `ParameterTree.iter_leaf_nodes`, traverse a set that holds an empty nested set. The
  traversal returned to the root and stopped with a `RecursionError`.
- **Breaking:** `ParameterSet.register_relation_rule` and `ParamGrid` keep their own copy of the
  targets and of the sweep values, so a later change of the list or of the dictionary passed by the
  caller has no effect on them. A generator of targets was consumed by the check of the names, and a
  generator of sweep values by the first traversal.
- `ParamComposer.set_precedence` keeps the names that a generator provides. The check consumed them,
  and the composed set was empty.
- **Breaking:** The arguments `include_only` and `exclude` of `Validator.validate` and
  `Validator.filter` accept the types of the rules, as documented, besides the rules themselves. With
  `include_only`, a type selected no check, so the validation passed without any check; with
  `exclude`, it removed none.
- The concept guide, the usage guide and the README name the classes and the arguments that exist.

### Changed

- `ParameterSet` declares the type of the nodes that it holds, `Param | ParamGrid | ParameterSet`,
  instead of `Param`. A type checker then asks to distinguish them before an access such as
  `params.data[name].rules`.
