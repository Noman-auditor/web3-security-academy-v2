import json
from pathlib import Path

p = Path(__file__).resolve().parents[1] / 'data' / 'curriculum.json'
data = json.loads(p.read_text(encoding='utf-8'))
modules, lessons = data.get('modules', []), data.get('lessons', [])
assert len(modules) == 12, f'Expected 12 modules, found {len(modules)}'
assert len(lessons) == 60, f'Expected 60 lessons, found {len(lessons)}'
ids = [lesson.get('id') for lesson in lessons]
assert len(ids) == len(set(ids)), 'Duplicate lesson IDs found'
module_ids = {m['id'] for m in modules}
for lesson in lessons:
    assert lesson.get('module_id') in module_ids, f"Unknown module for {lesson.get('id')}"
    assert lesson.get('title') and lesson.get('explanation'), f"Missing title/explanation: {lesson.get('id')}"
    quiz = lesson.get('quiz', [])
    assert quiz, f"Missing quiz: {lesson.get('id')}"
    for q in quiz:
        assert len(q.get('options', [])) >= 2, f"Invalid quiz options: {lesson.get('id')}"
        assert 0 <= q.get('answer', -1) < len(q['options']), f"Invalid quiz answer: {lesson.get('id')}"
print(f'Curriculum structure OK: {len(modules)} modules, {len(lessons)} unique lessons')
