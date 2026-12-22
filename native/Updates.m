// Sparkle owns the download, verification, replacement and relaunch.
#import <Cocoa/Cocoa.h>
#import <Sparkle/Sparkle.h>

@protocol GlideActivity
- (nullable NSString *)glideWaitReason;
@end

@interface GlideUpdateDriver : SPUStandardUserDriver <SPUUpdaterDelegate>
@property(nonatomic, strong) id<GlideActivity> activity;
@property(nonatomic, copy) dispatch_block_t resumeInstall;
@property(nonatomic, strong) NSPanel *waitingPanel;
@property(nonatomic, strong) NSTextField *reasonLabel;
@end

@implementation GlideUpdateDriver

- (BOOL)updater:(SPUUpdater *)updater shouldProceedWithUpdate:(SUAppcastItem *)item
    updateCheck:(SPUUpdateCheck)check error:(NSError **)error {
    NSString *reason = [self.activity glideWaitReason];
    if (!reason) return YES;
    if (error) {
        *error = [NSError errorWithDomain:@"app.glide.desktop" code:1 userInfo:@{
            NSLocalizedDescriptionKey: reason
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
    NSString *reason = [self.activity glideWaitReason];
    if (!reason) return NO;

    // Replace Sparkle's completed extraction UI without taking focus from the task.
    [super dismissUpdateInstallation];
    self.resumeInstall = install;
    self.waitingPanel = [[NSPanel alloc] initWithContentRect:NSMakeRect(0, 0, 360, 80)
        styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskNonactivatingPanel
        backing:NSBackingStoreBuffered defer:NO];
    self.waitingPanel.title = @"Glide will restart when idle";
    self.waitingPanel.hidesOnDeactivate = NO;
    self.reasonLabel = [NSTextField wrappingLabelWithString:reason];
    self.reasonLabel.frame = NSMakeRect(20, 14, 320, 46);
    [self.waitingPanel.contentView addSubview:self.reasonLabel];
    [self.waitingPanel center];
    [self.waitingPanel orderFront:nil];
    return YES;
}

- (void)clearPostponedInstall {
    self.resumeInstall = nil;
    [self.waitingPanel orderOut:nil];
    self.waitingPanel = nil;
    self.reasonLabel = nil;
}

- (void)dismissUpdateInstallation {
    [self clearPostponedInstall];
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
    if (!install) return;
    NSString *reason = [self.driver.activity glideWaitReason];
    if (reason) {
        self.driver.reasonLabel.stringValue = reason;
        return;
    }
    [self.driver clearPostponedInstall];
    install();
}
@end
