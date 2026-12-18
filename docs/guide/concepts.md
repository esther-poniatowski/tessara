# Concepts

## Parameters

The `Param` class represents a single parameter with:

- **default**: Default value, returned until a runtime value is set
- **rules**: Validation rules, which constrain the type and the value

## ParameterSet

A `ParameterSet` groups related parameters together:

- Dot notation access (`params.learning_rate`)
- Dictionary-like interface (`params["learning_rate"]`)
- Serialization (`to_dict()`, `from_dict()`)
- Iteration over parameter names and values

## Validation Rules

Rules validate parameter values:

- **RangeRule**: Check numeric bounds
- **OptionRule**: Validate against allowed values
- **TypeRule**: Enforce type constraints
- **PatternRule**: Match a regular expression
- **CustomRule**: Apply a function that returns a boolean
- **AndRule**: Combine rules with AND logic
- **OrRule**: Combine rules with OR logic

Example:

```python
from tessara.validation.rules import AndRule, OptionRule, RangeRule

# Composite rule: the value must be in the range AND among the options
rule = AndRule(
    RangeRule(ge=0.0, le=1.0),
    OptionRule([0.1, 0.5, 1.0]),
)
```

`MultiValueRule` constrains several parameters of a set together, such as a lower and an upper bound.

## ParamGrid and Sweeping

`ParamGrid` wraps a `Param` with multiple values to sweep:

```python
from tessara.core.parameters import Param, ParamGrid, ParameterSet

params = ParameterSet(
    lr=ParamGrid(Param(default=0.01), sweep_values=[0.01, 0.001, 0.0001]),
    epochs=Param(default=100),
)
```

`ParamSweeper` generates all combinations lazily:

```python
from tessara.handling.sweeper import ParamSweeper

sweeper = ParamSweeper(params)
for combo in sweeper.generate():
    run_experiment(combo)
```
