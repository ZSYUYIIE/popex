## MODIFIED Requirements

### Requirement: Open to one computer unless chosen otherwise
Every documented way to start PopEx SHALL open it only to the computer it runs on. How to open it to a network SHALL be documented together with what others can then do. While others can open it, the page SHALL say so, with the address to open and with what others can do.

#### Scenario: Docker
- **WHEN** PopEx is started with the Docker Compose file of the repository
- **THEN** its port cannot be reached from another computer

#### Scenario: Reading from a tablet
- **WHEN** PopEx was started for the network
- **THEN** its page says that it is open to the network, names the address to open on a tablet or phone in the same network, and says that everyone in it can listen to, change and delete the recordings

#### Scenario: Only this computer
- **WHEN** PopEx was started as documented
- **THEN** no address is named, and the page says how to open it to a network and what that means

#### Scenario: In a container
- **WHEN** PopEx runs in Docker, where it cannot know the address of the computer
- **THEN** it names no address, and says which setting opens it
