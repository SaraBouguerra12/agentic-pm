from analysis_samples import library_chunks, library_profile

from agentic_pm.analysis.grounding import normalise, verify_sources


def test_a_faithful_profile_is_fully_verified():
    report = verify_sources(library_profile(), library_chunks())
    assert report.unverified == []
    assert report.rate == 1.0
    assert report.checked == report.verified > 10


def test_an_invented_quote_is_reported_with_the_item_id():
    profile = library_profile()
    profile.requirements[0].sources[0].quote = "Librarians can export the catalogue to Excel"
    report = verify_sources(profile, library_chunks())
    assert [u.item_id for u in report.unverified] == ["FR-1"]
    assert report.unverified[0].reason == "quote not in section"
    assert report.rate < 1.0


def test_a_real_quote_cited_under_the_wrong_section_is_rejected():
    profile = library_profile()
    profile.requirements[1].sources[0].section = "2.3"
    report = verify_sources(profile, library_chunks())
    assert [u.item_id for u in report.unverified] == ["FR-2"]


def test_a_section_that_does_not_exist_is_rejected():
    profile = library_profile()
    profile.requirements[0].sources[0].section = "9.9"
    report = verify_sources(profile, library_chunks())
    assert report.unverified[0].reason == "section does not exist"


def test_a_quote_without_a_section_is_checked_against_the_whole_specification():
    profile = library_profile()
    profile.requirements[0].sources[0].section = None
    assert verify_sources(profile, library_chunks()).unverified == []
    profile.requirements[0].sources[0].quote = "nothing like this anywhere"
    assert len(verify_sources(profile, library_chunks()).unverified) == 1


def test_table_cells_can_be_quoted():
    profile = library_profile()
    nfr = next(r for r in profile.requirements if r.id == "NFR-1")
    assert verify_sources(profile, library_chunks()).unverified == []
    assert "fast" in nfr.sources[0].quote


def test_questions_sources_are_checked_too():
    profile = library_profile()
    profile.questions[0].sources[1].quote = "A member can have at most 9 loans at a time"
    report = verify_sources(profile, library_chunks())
    assert [u.item_id for u in report.unverified] == ["Q-1"]


def test_ellipsis_fragments_must_appear_in_order():
    profile = library_profile()
    source = profile.requirements[1].sources[0]
    source.quote = "Members can borrow ... at the same time"
    assert verify_sources(profile, library_chunks()).unverified == []
    source.quote = "at the same time ... Members can borrow"
    assert len(verify_sources(profile, library_chunks()).unverified) == 1


def test_normalisation_ignores_case_markup_quotes_and_spacing():
    assert normalise("**Members**  can\nborrow \u2019books\u2019") == "members can borrow 'books'"
    assert normalise("a \u2014 b") == "a - b"
