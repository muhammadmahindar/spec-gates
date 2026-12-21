export default async function* report(events) {
  let summary
  let assertions = 0
  let parents = 0
  let invalid = false
  let errors = false
  for await (const { type, data } of events) {
    if (type === 'test:summary' && !data.file) summary = data
    if (type !== 'test:fail' || data.todo || data.skip) continue
    const { error, type: kind } = data.details
    if (error?.exitCode != null || error?.signal) {
      invalid = true
    } else if (error?.failureType === 'subtestsFailed') {
      if (kind === 'test') parents++
    } else if (kind === 'test' && error?.failureType === 'testCodeFailure' &&
               error.cause?.code === 'ERR_ASSERTION' && error.cause?.name === 'AssertionError') {
      assertions++
    } else {
      errors = true
    }
  }
  if (invalid || !summary) yield 'invalid'
  else if (errors || summary.counts.cancelled) yield 'test-error'
  else if (summary.success && summary.counts.passed) yield 'passed'
  else if (assertions && assertions + parents === summary.counts.failed) yield 'failed'
  else yield 'invalid'
}
