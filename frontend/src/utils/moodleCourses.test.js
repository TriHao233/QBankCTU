import test from 'node:test';
import assert from 'node:assert/strict';

import {
  chooseMoodlePublicationFields,
  cleanCourseMappings,
  moodleCourseLabel,
  moodleCoursePrompt,
  moodlePublicationFields,
  pickMoodleCourse,
} from './moodleCourses.js';

const courses = [
  { target_id: 't1', site_key: 'ctu', site_name: 'CTU', course_id: 'ctdl-k48', course_name: 'CTDL K48', category_id: 'qb' },
  { target_id: 't1', site_key: 'ctu', site_name: 'CTU', course_id: 'ctdl-k49', course_name: '', category_id: null },
];

test('course labels and prompt list every mapped course', () => {
  assert.equal(moodleCourseLabel(courses[0]), 'CTDL K48 (ctdl-k48) · CTU');
  assert.equal(moodleCourseLabel(courses[1]), 'ctdl-k49 · CTU');
  assert.match(moodleCoursePrompt(courses), /2\. ctdl-k49 · CTU/);
});

test('pick accepts only an in-range number', () => {
  assert.equal(pickMoodleCourse(courses, ' 2 '), courses[1]);
  assert.equal(pickMoodleCourse(courses, null), null);
  assert.equal(pickMoodleCourse(courses, '0'), null);
  assert.equal(pickMoodleCourse(courses, '3'), null);
  assert.equal(pickMoodleCourse(courses, 'abc'), null);
});

test('publication fields carry target and course, category only when mapped', () => {
  assert.deepEqual(moodlePublicationFields(courses[0]), {
    target_id: 't1', moodle_site_id: 'ctu', course_id: 'ctdl-k48', category_id: 'qb',
  });
  assert.deepEqual(moodlePublicationFields(courses[1]), { target_id: 't1', moodle_site_id: 'ctu', course_id: 'ctdl-k49' });
  assert.deepEqual(moodlePublicationFields(null), {});
});

test('choice prompts only when several courses are mapped', () => {
  let prompted = 0;
  const answer = (value) => () => { prompted += 1; return value; };
  assert.deepEqual(chooseMoodlePublicationFields([], answer('1')), {});
  assert.equal(chooseMoodlePublicationFields([courses[0]], answer('1')).course_id, 'ctdl-k48');
  assert.equal(prompted, 0);
  assert.equal(chooseMoodlePublicationFields(courses, answer('2')).course_id, 'ctdl-k49');
  assert.equal(chooseMoodlePublicationFields(courses, answer(null)), null);
  assert.equal(prompted, 2);
});

test('incomplete mapping rows are dropped and text trimmed', () => {
  assert.deepEqual(cleanCourseMappings([
    { subject_id: ' s1 ', course_id: ' c1 ', course_name: '', category_id: '' },
    { subject_id: 's2', course_id: '' },
    { subject_id: '', course_id: 'c3' },
  ]), [{ subject_id: 's1', course_id: 'c1', course_name: '', category_id: '' }]);
});
