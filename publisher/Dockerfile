FROM alpine:3.19

RUN apk add --no-cache ffmpeg busybox-extras

COPY publish.sh /publish.sh
RUN chmod +x /publish.sh

CMD ["/publish.sh"]
