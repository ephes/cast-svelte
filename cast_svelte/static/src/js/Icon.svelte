<script lang="ts" module>
  export const PATHS = {
    play: "M21.8 11.6C17.2 13.3 12.6 19 8.4 20.9C4.8 22.4 3 19.2 3.2 13.6C3.4 8.2 3.4 4.4 6.4 3.1C9.9 1.6 15.8 8.2 21.8 11.6Z",
    pause: "M7.2 2.6C10 6.5 11 12.4 8.3 19.6C7.7 21.3 6.2 21.4 5.4 19.8C2.6 13.6 3.6 7 7.2 2.6ZM17 2.6C20.6 7 21.6 13.6 18.8 19.8C18 21.4 16.5 21.3 15.9 19.6C13.2 12.4 14.2 6.5 17 2.6Z",
    close: "M6.4 5 5 6.4l5.6 5.6L5 17.6 6.4 19l5.6-5.6 5.6 5.6 1.4-1.4-5.6-5.6L19 6.4 17.6 5 12 10.6z",
    previous: "M15.5 4.5 8 12l7.5 7.5 1.5-1.5-6-6 6-6z",
    next: "M8.5 4.5 7 6l6 6-6 6 1.5 1.5L16 12z",
  };
</script>

<script lang="ts">
  let { name }: { name: keyof typeof PATHS } = $props();
</script>

<svg class="sv-icon" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" focusable="false"><path d={PATHS[name]} /></svg>
