#import <UIKit/UIKit.h>
#import <Security/Security.h>

@interface Delegate : UIResponder <UIApplicationDelegate>
@property(nonatomic, strong) UIWindow *window;
@end

@implementation Delegate
- (void)runProbe:(UIApplication *)app {
    static dispatch_once_t once;
    dispatch_once(&once, ^{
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
            OSStatus a = SecItemAdd((__bridge CFDictionaryRef)add, NULL);
            NSMutableDictionary *read = q.mutableCopy;
            read[(__bridge id)kSecReturnData] = @YES;
            CFTypeRef result = NULL;
            OSStatus r = SecItemCopyMatching((__bridge CFDictionaryRef)read, &result);
            if (result) CFRelease(result);
            OSStatus d = SecItemDelete((__bridge CFDictionaryRef)q);
            [cases addObject:@{
                @"explicitGroup": explicit,
                @"add": @(a),
                @"read": @(r),
                @"delete": @(d),
            }];
        }
        NSDictionary *report = @{
            @"protectedData": @(app.protectedDataAvailable),
            @"cases": cases,
        };
        NSData *json = [NSJSONSerialization dataWithJSONObject:report options:0 error:nil];
        NSURL *dir = [[NSFileManager defaultManager] URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
        [[NSFileManager defaultManager] createDirectoryAtURL:dir withIntermediateDirectories:YES attributes:nil error:nil];
        [json writeToURL:[dir URLByAppendingPathComponent:@"keychain.json"] atomically:YES];
        NSString *line = [[NSString alloc] initWithData:json encoding:NSUTF8StringEncoding];
        NSLog(@"KEYCHAIN_PROBE_JSON=%@", line);
    });
}

- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)options {
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    self.window.rootViewController = [UIViewController new];
    [self.window makeKeyAndVisible];
    [self runProbe:app];
    return YES;
}

- (void)applicationDidBecomeActive:(UIApplication *)app {
    [self runProbe:app];
}
@end

int main(int argc, char **argv) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass(Delegate.class));
    }
}
