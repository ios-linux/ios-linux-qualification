#import <UIKit/UIKit.h>
#import <Security/Security.h>
#include <stdio.h>

@interface Delegate : UIResponder <UIApplicationDelegate>
@end

@interface SceneDelegate : UIResponder <UIWindowSceneDelegate>
@property(nonatomic, strong) UIWindow *window;
@end

static void runKeychainProbe(UIApplication *app) {
    BOOL protectedData = app.protectedDataAvailable;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
            NSMutableArray *cases = [NSMutableArray array];
            for (NSNumber *explicit in @[@NO, @YES]) {
                NSMutableDictionary *q = [@{
                    (__bridge id)kSecClass: (__bridge id)kSecClassGenericPassword,
                    (__bridge id)kSecAttrService: @"synthetic.keychain.diag",
                    (__bridge id)kSecAttrAccount: NSUUID.UUID.UUIDString,
                } mutableCopy];
                if (explicit.boolValue) {
                    q[(__bridge id)kSecAttrAccessGroup] = @"org.ioslinuxqualification.xtool";
                }
                NSMutableDictionary *add = q.mutableCopy;
                add[(__bridge id)kSecAttrAccessible] = (__bridge id)kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly;
                add[(__bridge id)kSecValueData] = [@"probe" dataUsingEncoding:NSUTF8StringEncoding];
                fprintf(stderr, "group=%d calling add\n", explicit.boolValue);
                OSStatus a = SecItemAdd((__bridge CFDictionaryRef)add, NULL);
                fprintf(stderr, "group=%d add=%d\n", explicit.boolValue, (int)a);
                NSMutableDictionary *read = q.mutableCopy;
                read[(__bridge id)kSecReturnData] = @YES;
                CFTypeRef result = NULL;
                fprintf(stderr, "group=%d calling read\n", explicit.boolValue);
                OSStatus r = SecItemCopyMatching((__bridge CFDictionaryRef)read, &result);
                fprintf(stderr, "group=%d read=%d\n", explicit.boolValue, (int)r);
                if (result) CFRelease(result);
                fprintf(stderr, "group=%d calling delete\n", explicit.boolValue);
                OSStatus d = SecItemDelete((__bridge CFDictionaryRef)q);
                fprintf(stderr, "group=%d delete=%d\n", explicit.boolValue, (int)d);
                [cases addObject:@{
                    @"explicitGroup": explicit,
                    @"add": @(a),
                    @"read": @(r),
                    @"delete": @(d),
                }];
            }
            NSDictionary *report = @{
                @"protectedData": @(protectedData),
                @"cases": cases,
            };
            NSData *json = [NSJSONSerialization dataWithJSONObject:report options:0 error:nil];
            NSURL *dir = [[NSFileManager defaultManager] URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
            [[NSFileManager defaultManager] createDirectoryAtURL:dir withIntermediateDirectories:YES attributes:nil error:nil];
            [json writeToURL:[dir URLByAppendingPathComponent:@"keychain.json"] atomically:YES];
            NSString *line = [[NSString alloc] initWithData:json encoding:NSUTF8StringEncoding];
            fprintf(stderr, "KEYCHAIN_PROBE_JSON=%s\n", line.UTF8String);
        });
    });
}

@implementation Delegate
- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)options {
    runKeychainProbe(app);
    return YES;
}

- (UISceneConfiguration *)application:(UIApplication *)application
configurationForConnectingSceneSession:(UISceneSession *)connectingSceneSession
                              options:(UISceneConnectionOptions *)options {
    return [[UISceneConfiguration alloc] initWithName:@"Default Configuration"
                                          sessionRole:connectingSceneSession.role];
}
@end

@implementation SceneDelegate
- (void)scene:(UIScene *)scene
willConnectToSession:(UISceneSession *)session
      options:(UISceneConnectionOptions *)connectionOptions {
    if ([scene isKindOfClass:[UIWindowScene class]]) {
        self.window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
        self.window.rootViewController = [UIViewController new];
        [self.window makeKeyAndVisible];
    }
    runKeychainProbe(UIApplication.sharedApplication);
}
@end

int main(int argc, char **argv) {
    @autoreleasepool {
        setvbuf(stderr, NULL, _IONBF, 0);
        fputs("KeychainProbe entered main\n", stderr);
        return UIApplicationMain(argc, argv, nil, NSStringFromClass(Delegate.class));
    }
}
