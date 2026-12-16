export function moodleCourseLabel(course) {
  const name = course.course_name ? `${course.course_name} (${course.course_id})` : course.course_id;
  return `${name} · ${course.site_name || course.site_key}`;
}

export function moodleCoursePrompt(courses) {
  return [
    'Chọn khóa học Moodle đích (nhập số thứ tự):',
    ...courses.map((course, index) => `${index + 1}. ${moodleCourseLabel(course)}`),
  ].join('\n');
}

// Returns the chosen course, or null when the answer is cancelled or out of range.
export function pickMoodleCourse(courses, answer) {
  if (answer === null || answer === undefined) return null;
  const index = Number.parseInt(String(answer).trim(), 10);
  if (!Number.isInteger(index) || index < 1 || index > courses.length) return null;
  return courses[index - 1];
}

export function moodlePublicationFields(course) {
  if (!course) return {};
  return {
    target_id: course.target_id,
    moodle_site_id: course.site_key,
    course_id: course.course_id,
    ...(course.category_id ? { category_id: course.category_id } : {}),
  };
}

// {} keeps the target default (no mapping), null means the user cancelled the choice.
export function chooseMoodlePublicationFields(courses = [], promptFn) {
  if (!courses.length) return {};
  if (courses.length === 1) return moodlePublicationFields(courses[0]);
  const course = pickMoodleCourse(courses, promptFn(moodleCoursePrompt(courses)));
  return course ? moodlePublicationFields(course) : null;
}

export function emptyCourseMapping() {
  return { subject_id: '', course_id: '', course_name: '', category_id: '' };
}

export function cleanCourseMappings(mappings = []) {
  return mappings
    .map((item) => ({
      subject_id: (item.subject_id || '').trim(),
      course_id: (item.course_id || '').trim(),
      course_name: (item.course_name || '').trim(),
      category_id: (item.category_id || '').trim(),
    }))
    .filter((item) => item.subject_id && item.course_id);
}
