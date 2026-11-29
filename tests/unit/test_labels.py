from agent.labels import DEFINITIONS, ISSUES


def test_definitions_match_issues():
    assert set(DEFINITIONS) <= set(ISSUES)