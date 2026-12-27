## ADDED Requirements

### Requirement: Other websites are kept out
PopEx SHALL do nothing for a page of another website, and SHALL NOT answer under a name that another website could have in the public DNS, unless that name is set by the person who runs it. Its own pages, and programs on the computer that are no browser, SHALL work without any setting.

#### Scenario: A page sends a recording
- **WHEN** a page of another website sends an upload to PopEx through the browser
- **THEN** it is refused, and no recording is added

#### Scenario: A foreign name points at this computer
- **WHEN** PopEx is asked under a public name that is not set
- **THEN** it answers with nothing but how to open it

### Requirement: Open to one computer unless chosen otherwise
Every documented way to start PopEx SHALL open it only to the computer it runs on. How to open it to a network SHALL be documented together with what others can then do.

#### Scenario: Docker
- **WHEN** PopEx is started with the Docker Compose file of the repository
- **THEN** its port cannot be reached from another computer
