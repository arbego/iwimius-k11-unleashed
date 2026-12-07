package local.k11.settings;

import android.content.Context;
import android.util.Log;
import android.view.KeyEvent;
import android.view.View;
import android.widget.ImageView;
import android.widget.Toast;
import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.List;

/** An independent switch in the stock Image Mode list. No keystone writes. */
public final class GameModeMenu {
    private static final String TAG = "K11GameModeMenu";
    private static final int IMAGE_MODE = 0x5100;
    private static final int ITEM_ID = 0x51f0;
    private static WeakReference<Object> owner = new WeakReference<>(null);

    private static Object field(Object value, String name) throws Exception {
        Field f = value.getClass().getDeclaredField(name);
        f.setAccessible(true);
        return f.get(value);
    }

    private static Object instance(String name) throws Exception {
        return Class.forName(name).getMethod("getInstance").invoke(null);
    }

    private static int source() throws Exception {
        Object manager = instance("com.hisilicon.android.tvapi.impl.SourceManagerImpl");
        return (Integer) manager.getClass().getMethod("getCurSourceId", int.class).invoke(manager, 0);
    }

    private static boolean hdmi(int source) {
        return source >= 9 && source <= 12;
    }

    private static int mode() throws Exception {
        Object picture = instance("com.hisilicon.android.tvapi.impl.PictureImpl");
        return (Integer) picture.getClass().getMethod("getGameMode").invoke(picture);
    }

    private static void set(Object bean, String name, Class<?> type, Object value) throws Exception {
        bean.getClass().getMethod(name, type).invoke(bean, value);
    }

    public static void append(Object service, int menu) {
        if (menu != IMAGE_MODE) return;
        try {
            owner = new WeakReference<>(service);
            List<Object> items = (List<Object>) field(service, "DetailList");
            Object bean = Class.forName("com.yaber.tvsettings.bean.ItemBean")
                    .getDeclaredConstructor().newInstance();
            boolean available = hdmi(source());
            set(bean, "setId", int.class, ITEM_ID);
            set(bean, "setType", int.class, 2);
            set(bean, "setmName", String.class, available ? "Game Mode" : "Game Mode (HDMI)");
            set(bean, "setSwitchStatus", boolean.class, available && mode() == 1);
            items.add(bean);
        } catch (Exception e) {
            Log.e(TAG, "Could not add Game Mode switch", e);
        }
    }

    private static void render(View view, Object bean) throws Exception {
        boolean available = hdmi(source());
        boolean enabled = available && mode() == 1;
        set(bean, "setSwitchStatus", boolean.class, enabled);
        view.setAlpha(available ? 1.0f : 0.55f);
        Context context = view.getContext();
        int iconId = context.getResources().getIdentifier(
                "projection_mode_iv_pointer", "id", context.getPackageName());
        int drawable = context.getResources().getIdentifier(enabled ?
                "ic_checkbox_open" : "ic_checkbox_close", "drawable", context.getPackageName());
        ImageView icon = view.findViewById(iconId);
        if (icon != null && drawable != 0) icon.setImageResource(drawable);
    }

    private static void toggle(View view, Object bean) {
        try {
            int currentSource = source();
            if (!hdmi(currentSource)) {
                Toast.makeText(view.getContext(), "Switch to HDMI to change Game Mode", Toast.LENGTH_SHORT).show();
                return;
            }
            int current = mode();
            if (current < 0 || current > 2) throw new IllegalStateException("Invalid Game Mode state");
            int target = current == 1 ? 0 : 1;
            Object picture = instance("com.hisilicon.android.tvapi.impl.PictureImpl");
            int result = (Integer) picture.getClass().getMethod("setGameMode", int.class)
                    .invoke(picture, target);
            if (result != 0 || source() != currentSource || mode() != target)
                throw new IllegalStateException("Native Game Mode request was not confirmed: " + result);
        } catch (Exception e) {
            Log.e(TAG, "Could not change Game Mode", e);
            Toast.makeText(view.getContext(), "Could not change Game Mode", Toast.LENGTH_SHORT).show();
        } finally {
            try { render(view, bean); }
            catch (Exception e) { Log.e(TAG, "Could not refresh Game Mode switch", e); }
        }
    }

    private static void back() {
        Object service = owner.get();
        if (service == null) return;
        try {
            Method m = service.getClass().getDeclaredMethod("showReturnWindow", int.class);
            m.setAccessible(true);
            m.invoke(service, ITEM_ID);
        } catch (Exception e) {
            Log.e(TAG, "Could not return from Game Mode row", e);
        }
    }

    public static void bind(Object holder, final Object bean) {
        try {
            View view = (View) holder.getClass().getField("view").get(holder);
            view.setAlpha(1.0f); // A recycled holder may previously have shown the HDMI-only row.
            if (bean == null || !bean.getClass().getName().equals("com.yaber.tvsettings.bean.ItemBean") ||
                    (Integer) bean.getClass().getMethod("getId").invoke(bean) != ITEM_ID) return;
            render(view, bean);
            view.setOnKeyListener(new View.OnKeyListener() {
                @Override public boolean onKey(View v, int key, KeyEvent event) {
                    if (key == KeyEvent.KEYCODE_DPAD_CENTER || key == KeyEvent.KEYCODE_ENTER) {
                        if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0)
                            toggle(v, bean);
                        return true;
                    }
                    if (key == KeyEvent.KEYCODE_BACK || key == KeyEvent.KEYCODE_DPAD_LEFT) {
                        if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) back();
                        return true;
                    }
                    return key == KeyEvent.KEYCODE_DPAD_RIGHT;
                }
            });
            view.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View v) { toggle(v, bean); }
            });
        } catch (Exception e) {
            Log.e(TAG, "Could not bind Game Mode switch", e);
        }
    }
}
