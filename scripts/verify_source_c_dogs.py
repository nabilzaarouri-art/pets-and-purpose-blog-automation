import json

def verify():
    with open(r'C:\Users\admin\.gemini\antigravity\scratch\trends_research\data\source_c_dogs.json', 'r', encoding='utf-8') as f:
        d = json.load(f)

    print('=== Top-level keys ===')
    print(list(d.keys()))

    print('=== Raw files count ===')
    print(len(d.get('raw_files', [])))
    assert len(d.get('raw_files', [])) == 12, f"Expected 12 raw files, found {len(d.get('raw_files', []))}"

    print('=== Keywords count ===')
    print(len(d.get('keywords', {})))
    assert len(d.get('keywords', {})) == 6, f"Expected 6 keywords, found {len(d.get('keywords', {}))}"

    print('=== Seeds count ===')
    print(len(d.get('seeds', {})))
    assert len(d.get('seeds', {})) == 6

    print('=== Blog proposals count ===')
    print(len(d.get('production_blog_proposals', [])))
    assert len(d.get('production_blog_proposals', [])) == 5

    for kw in d['keywords']:
        kwd = d['keywords'][kw]
        assert kwd['pet_type'] == 'dog'
        assert 'today 3-m' in kwd['timeframes']
        assert 'today 12-m' in kwd['timeframes']
        assert 'iot_summary' in kwd['timeframes']['today 3-m']
        assert 'rising_queries_cleaned' in kwd['timeframes']['today 3-m']
        assert 'top_queries_cleaned' in kwd['timeframes']['today 3-m']
        assert 'trend_direction_3m' in kwd['analysis']
        assert 'seasonality_classification_12m' in kwd['analysis']
        print(f"Keyword {kw}: OK | Board: {kwd['matching_pinterest_board']} | Direction: {kwd['analysis']['trend_direction']} | 3m Rising Cleaned: {len(kwd['timeframes']['today 3-m']['rising_queries_cleaned'])}")

    req_fields = ['working_title', 'pet', 'focus_keyword', 'secondary_keywords', 'trend_evidence', 'search_intent', 'why_now', 'pinterest_board', 'outline_angle', 'priority']
    allowed_boards = [
        "Pet Friendly Home Design",
        "New Pet Owner Tips",
        "Cat Behavior Problems",
        "Cat Litter Box Solutions",
        "Puppy Training Tips",
        "Homemade Dog Treat Recipes",
        "Reactive Dog Training",
        "Cat Enrichment Ideas"
    ]
    for i, p in enumerate(d['production_blog_proposals'], 1):
        for f in req_fields:
            assert f in p, f'Missing {f} in proposal {i}'
        assert p['pinterest_board'] in allowed_boards, f"Invalid board {p['pinterest_board']}"
        assert p['pet'] == 'dog'
        assert len(p['secondary_keywords']) >= 3
        print(f"Proposal {i}: \"{p['working_title']}\" -> Board: {p['pinterest_board']} | Priority: {p['priority']}")

    print("\nALL PROGRAMMATIC VERIFICATION CHECKS PASSED PERFECTLY!")

if __name__ == '__main__':
    verify()
