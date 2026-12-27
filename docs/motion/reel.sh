set -eo pipefail
cd "$(dirname "$0")"
node reel.cjs | python3 reel.py | gst-launch-1.0 -q fdsrc fd=0 ! rawvideoparse format=bgrx width=960 height=540 framerate=30/1 ! videoconvert ! vp8enc threads=3 deadline=50000 target-bitrate=2800000 ! webmmux ! filesink location=../KouWen-Spin.webm
