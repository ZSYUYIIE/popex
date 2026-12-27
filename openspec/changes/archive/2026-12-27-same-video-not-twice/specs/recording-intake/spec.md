## ADDED Requirements

### Requirement: The same video is not fetched twice by accident
A link to a video that a saved recording was, or is being, fetched from SHALL NOT be fetched again unless the musician asks for it once more. Links of one video in different forms SHALL count as the same. The page SHALL say which recording it is. A link that failed SHALL NOT count.

#### Scenario: Shared from the phone
- **WHEN** a video was added from the address bar and its "youtu.be" link is added later
- **THEN** nothing is fetched, and the page names the recording and offers to add it a second time with one more press

#### Scenario: A link that failed
- **WHEN** a link could not be fetched and is added again
- **THEN** it is fetched
