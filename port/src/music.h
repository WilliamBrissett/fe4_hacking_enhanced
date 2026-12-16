// Custom music playback from the port's music folder.
#ifndef FE4_MUSIC_H
#define FE4_MUSIC_H
#include <stdint.h>

void music_init(const char* dir);          // the music folder (ends with a slash); scans it
void music_rescan(void);
const char* music_dir(void);
int  music_count(void);                    // tracks found
const char* music_file(int track);         // file name for a track number, or NULL
void music_set_enabled(int on);
int  music_enabled(void);
int  music_start(int song, int resume);                // reports whether a replacement opened successfully
void music_command(unsigned command);

// the chip's registers ($2000-$2007)
uint8_t music_read(uint16_t adr);
void music_write(uint16_t adr, uint8_t v);

// add n stereo frames at 48 kHz to buf (volume 0-100 for the music alone)
void music_mix(int16_t* buf, int n, int volume);
int voice_clip_start(const char* path);
void voice_clip_stop(void);
void voice_clip_mix(int16_t* buf, int n);
int  music_playing(void);                  // track number playing from a file, 0 = none
int  music_last_request(void);             // the last song the game asked for (any song)
void music_note_request(int song);

// save states: playback state next to the game's
int  music_state_size(void);
void music_state_save(uint8_t* d);
int  music_state_load(const uint8_t* d, int n);  // returns the song to replay if its file is unavailable
void music_stop(void);
// write an MSU-1 track (44.1 kHz .pcm with its loop point) from any file the port can play
int  music_convert(const char* in, const char* out, char* err, int errn);
#endif
