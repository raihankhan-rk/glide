// Sparkle owns the download, verification, replacement and relaunch.
#import <Cocoa/Cocoa.h>
#import <Sparkle/Sparkle.h>

@protocol GlideActivity
- (BOOL)glideIsIdle;
@end

@interface GlideUpdateDriver : SPUStandardUserDriver <SPUUpdaterDelegate>
@property(nonatomic, strong) id<GlideActivity> activity;
@property(nonatomic, copy) dispatch_block_t resumeInstall;
@end

@implementation GlideUpdateDriver

- (BOOL)updater:(SPUUpdater *)updater shouldProceedWithUpdate:(SUAppcastItem *)item
    updateCheck:(SPUUpdateCheck)check error:(NSError **)error {
    if ([self.activity glideIsIdle]) return YES;
    if (error) {
        *error = [NSError errorWithDomain:@"app.glide.desktop" code:1 userInfo:@{
            NSLocalizedDescriptionKey: @"Glide is busy. Check for updates when your task or call ends."
        }];
    }
    return NO;
}

// Automatic downloads are disabled. The user has already chosen Install Update.
- (void)showReadyToInstallAndRelaunch:(void (^)(SPUUserUpdateChoice))reply {
    reply(SPUUserUpdateChoiceInstall);
}

// A new task or call may have started during download and verification.
- (BOOL)updater:(SPUUpdater *)updater shouldPostponeRelaunchForUpdate:(SUAppcastItem *)item
    untilInvokingBlock:(dispatch_block_t)install {
    if ([self.activity glideIsIdle]) return NO;
    self.resumeInstall = install;
    return YES;
}

- (void)dismissUpdateInstallation {
    self.resumeInstall = nil;
    [super dismissUpdateInstallation];
}
@end

@interface GlideUpdates : NSObject
@property(nonatomic, strong) SPUUpdater *updater;
@property(nonatomic, strong) GlideUpdateDriver *driver;
@end

@implementation GlideUpdates
- (instancetype)initWithActivity:(id<GlideActivity>)activity {
    self = [super init];
    if (self) {
        NSBundle *app = NSBundle.mainBundle;
        _driver = [[GlideUpdateDriver alloc] initWithHostBundle:app delegate:nil];
        _driver.activity = activity;
        _updater = [[SPUUpdater alloc] initWithHostBundle:app applicationBundle:app
                                              userDriver:_driver delegate:_driver];
        NSError *error = nil;
        if (![_updater startUpdater:&error]) {
            NSLog(@"Glide updater could not start: %@", error.localizedDescription);
            return nil;
        }
    }
    return self;
}

- (void)check {
    if (self.updater.canCheckForUpdates) [self.updater checkForUpdates];
}

- (void)resumeIfIdle {
    dispatch_block_t install = self.driver.resumeInstall;
    if (install && [self.driver.activity glideIsIdle]) {
        self.driver.resumeInstall = nil;
        install();
    }
}
@end
