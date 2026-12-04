#import <Foundation/Foundation.h>
#import <dispatch/dispatch.h>

#include <arpa/inet.h>
#include <errno.h>
#include <poll.h>
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

static void writeMarker(NSString *directory, NSString *name, NSString *value) {
    [value writeToFile:[directory stringByAppendingPathComponent:name]
        atomically:YES encoding:NSUTF8StringEncoding error:NULL];
}

static int openSocket(void) {
    return socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
}

static BOOL configureConnection(int fd) {
    struct timeval timeout = { .tv_sec = 15 };
    int enabled = 1;
    return setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &enabled, sizeof(enabled)) == 0
        && setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) == 0
        && setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) == 0;
}

static NSString *socketError(NSString *operation) {
    int error = errno;
    return [NSString stringWithFormat:@"%@ failed: errno=%d (%s)", operation, error, strerror(error)];
}

static BOOL transfer(int fd, NSData *frame, BOOL sending) {
    NSMutableData *buffer = [frame mutableCopy];
    uint8_t *bytes = buffer.mutableBytes;
    NSUInteger offset = 0;
    while (offset < buffer.length) {
        size_t remaining = buffer.length - offset;
        ssize_t count = sending ? send(fd, bytes + offset, remaining, 0)
                                : recv(fd, bytes + offset, remaining, 0);
        if (count < 0 && errno == EINTR) {
            continue;
        }
        if (count <= 0) {
            if (count == 0) {
                errno = ECONNRESET;
            }
            return NO;
        }
        offset += (NSUInteger)count;
    }
    if (!sending && ![buffer isEqualToData:frame]) {
        errno = EPROTO;
        return NO;
    }
    return YES;
}

static NSString *exchange(int fd, NSString *token, NSUInteger round, BOOL host) {
    NSData *request = [[NSString stringWithFormat:@"JOIN %@ %lu\n", token, (unsigned long)round]
        dataUsingEncoding:NSUTF8StringEncoding];
    NSData *reply = [[NSString stringWithFormat:@"ACK %@ %lu\n", token, (unsigned long)round]
        dataUsingEncoding:NSUTF8StringEncoding];
    if (!configureConnection(fd)) {
        return socketError(@"setsockopt");
    }
    if (!transfer(fd, request, !host)) {
        return socketError(@"join frame");
    }
    if (!transfer(fd, reply, host)) {
        return socketError(@"ack frame");
    }
    return nil;
}

static NSString *hostSession(int listener, struct sockaddr_in address, NSString *directory, NSString *token) {
    socklen_t length = sizeof(address);
    if (bind(listener, (struct sockaddr *)&address, length) != 0
        || listen(listener, 2) != 0
        || getsockname(listener, (struct sockaddr *)&address, &length) != 0) {
        return socketError(@"bind/listen/getsockname");
    }
    writeMarker(directory, @"peer-ready.txt", [NSString stringWithFormat:@"%u\n", ntohs(address.sin_port)]);
    for (NSUInteger round = 1; round <= 2; round++) {
        struct pollfd state = { .fd = listener, .events = POLLIN };
        int ready = poll(&state, 1, 90000);
        if (ready == 0) {
            return [NSString stringWithFormat:@"accept timed out on round %lu", (unsigned long)round];
        }
        if (ready < 0) {
            return socketError(@"poll");
        }
        int connection = accept(listener, NULL, NULL);
        if (connection < 0) {
            return socketError(@"accept");
        }
        NSString *error = exchange(connection, token, round, YES);
        close(connection);
        if (error) {
            return error;
        }
    }
    return nil;
}

static NSString *joinSession(struct sockaddr_in address, NSString *token) {
    for (NSUInteger round = 1; round <= 2; round++) {
        int connection = openSocket();
        if (connection < 0) {
            return socketError(@"socket");
        }
        NSString *error = connect(connection, (struct sockaddr *)&address, sizeof(address)) == 0
            ? exchange(connection, token, round, NO) : socketError(@"connect");
        close(connection);
        if (error) {
            return error;
        }
    }
    return nil;
}

void qualificationStartPeerNetwork(NSString *directory) {
    NSDictionary<NSString *, NSString *> *environment = NSProcessInfo.processInfo.environment;
    NSString *role = environment[@"QUALIFICATION_PEER_ROLE"];
    if (!role) {
        return;
    }
    NSString *token = environment[@"QUALIFICATION_PEER_TOKEN"];
    BOOL host = [role isEqualToString:@"host"];
    NSInteger port = environment[@"QUALIFICATION_PEER_PORT"].integerValue;
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        @autoreleasepool {
            NSString *error = nil;
            struct sockaddr_in address = {
                .sin_len = sizeof(address),
                .sin_family = AF_INET,
                .sin_port = htons((uint16_t)port),
                .sin_addr.s_addr = htonl(INADDR_LOOPBACK),
            };
            BOOL validJoin = [role isEqualToString:@"join"] && port >= 1 && port <= UINT16_MAX;
            if (token.length != 32 || (!host && !validJoin)) {
                error = @"invalid role, token or port";
            } else if (host) {
                int listener = openSocket();
                if (listener < 0) {
                    error = socketError(@"socket");
                } else {
                    error = hostSession(listener, address, directory, token);
                    close(listener);
                }
            } else {
                error = joinSession(address, token);
            }
            NSString *result = error ? [NSString stringWithFormat:@"%@ failed: %@\n", role, error]
                                     : [NSString stringWithFormat:@"%@ passed rounds=2\n", role];
            writeMarker(directory, @"peer-result.txt", result);
        }
    });
}
