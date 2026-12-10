// Core Audio provides stable device UIDs even when macOS changes the default output.
#import <Foundation/Foundation.h>
#import <AVFAudio/AVFAudio.h>
#import <CoreAudio/CoreAudio.h>

static AudioObjectPropertyAddress prop(AudioObjectPropertySelector selector) {
    return (AudioObjectPropertyAddress){selector, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain};
}

static NSString *deviceString(AudioDeviceID device, AudioObjectPropertySelector selector) {
    AudioObjectPropertyAddress address = prop(selector);
    CFStringRef value = NULL;
    UInt32 size = sizeof(value);
    if (AudioObjectGetPropertyData(device, &address, 0, NULL, &size, &value) != noErr) return nil;
    return CFBridgingRelease(value);
}

static NSArray *outputs(void) {
    AudioObjectPropertyAddress address = prop(kAudioHardwarePropertyDevices);
    UInt32 size = 0;
    if (AudioObjectGetPropertyDataSize(kAudioObjectSystemObject, &address, 0, NULL, &size) != noErr || !size) return @[];
    NSMutableData *buffer = [NSMutableData dataWithLength:size];
    if (AudioObjectGetPropertyData(kAudioObjectSystemObject, &address, 0, NULL, &size, buffer.mutableBytes) != noErr) return @[];
    const AudioDeviceID *ids = buffer.bytes;
    NSMutableArray *devices = [NSMutableArray array];
    for (NSUInteger i = 0; i < size / sizeof(*ids); i++) {
        UInt32 transport = 0, n = sizeof(transport);
        address = prop(kAudioDevicePropertyTransportType);
        if (AudioObjectGetPropertyData(ids[i], &address, 0, NULL, &n, &transport) != noErr) continue;
        if (transport != kAudioDeviceTransportTypeBluetooth && transport != kAudioDeviceTransportTypeBluetoothLE) continue;
        address = prop(kAudioDevicePropertyStreams);
        address.mScope = kAudioDevicePropertyScopeOutput;
        if (AudioObjectGetPropertyDataSize(ids[i], &address, 0, NULL, &n) != noErr || !n) continue;
        NSString *uid = deviceString(ids[i], kAudioDevicePropertyDeviceUID);
        NSString *name = deviceString(ids[i], kAudioObjectPropertyName);
        if (uid && name) [devices addObject:@{@"uid":uid, @"name":name}];
    }
    return devices;
}

@interface Playback : NSObject <AVAudioPlayerDelegate>
@property BOOL finished;
@property BOOL success;
@end
@implementation Playback
- (void)audioPlayerDidFinishPlaying:(AVAudioPlayer *)player successfully:(BOOL)flag {
    self.success = flag;
    self.finished = YES;
}
- (void)audioPlayerDecodeErrorDidOccur:(AVAudioPlayer *)player error:(NSError *)error {
    self.finished = YES;
}
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSArray *devices = outputs();
        if (argc == 2 && !strcmp(argv[1], "list")) {
            NSData *json = [NSJSONSerialization dataWithJSONObject:devices options:0 error:NULL];
            fwrite(json.bytes, 1, json.length, stdout);
            return 0;
        }
        if (argc != 4 || strcmp(argv[1], "play")) return 1;
        NSString *uid = [NSString stringWithUTF8String:argv[2]];
        if (![[devices valueForKey:@"uid"] containsObject:uid]) return 2;
        NSURL *file = [NSURL fileURLWithPath:[NSString stringWithUTF8String:argv[3]]];
        AVAudioPlayer *player = [[AVAudioPlayer alloc] initWithContentsOfURL:file error:NULL];
        if (!player) return 3;
        Playback *state = [Playback new];
        player.delegate = state;
        player.currentDevice = uid;
        if (![player.currentDevice isEqualToString:uid] || ![player prepareToPlay]) return 2;
        if (![player.currentDevice isEqualToString:uid] || ![player play]) return 2;
        NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:player.duration + 8];
        while (!state.finished && [deadline timeIntervalSinceNow] > 0) {
            @autoreleasepool {
                [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.15]];
                if (![player.currentDevice isEqualToString:uid] || ![[outputs() valueForKey:@"uid"] containsObject:uid]) {
                    [player stop];
                    return 2;
                }
            }
        }
        return state.success ? 0 : 3;
    }
}
