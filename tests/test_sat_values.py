import pytest

from griductive.sat.models import CNF, SATOutcome, SATResult, SolverStats, validate_sat_result


@pytest.mark.parametrize(
    "arguments", [(-1, ()), (True, ()), (1, ((0,),)), (1, ((2,),)), (1, ((True,),)), (1, [[1]])]
)
def test_invalid_cnf(arguments):
    with pytest.raises(ValueError):
        CNF(*arguments)


@pytest.mark.parametrize(
    "result",
    [
        SATResult(SATOutcome.SAT, (True,)),
        SATResult(SATOutcome.SAT, (False, False)),
        SATResult(SATOutcome.SAT, (True, 0)),
        SATResult(SATOutcome.UNSAT, (True, False)),
        SATResult(SATOutcome.SAT, (True, False), SolverStats(decisions=-1)),
        SATResult(SATOutcome.SAT, (True, False), SolverStats(runtime_seconds=float("nan"))),
    ],
)
def test_invalid_sat_models_and_statistics(result):
    with pytest.raises(ValueError):
        validate_sat_result(CNF(2, ((1,),)), result)


def test_sat_model_validation_respects_declared_universe_and_assumptions():
    cnf = CNF(2, ((1,),))
    result = SATResult(SATOutcome.SAT, (True, False))
    validate_sat_result(cnf, result, (-2,))
    with pytest.raises(ValueError):
        validate_sat_result(cnf, result, (2,))
    with pytest.raises(ValueError):
        validate_sat_result(cnf, result, (3,))
