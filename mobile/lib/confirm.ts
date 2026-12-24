import { Alert, Platform } from "react-native";

// react native's Alert does nothing on web, so use the browser's own dialog there
export function confirmDelete(title: string, body: string, yes: string, no: string, onYes: () => void): void {
  if (Platform.OS === "web") {
    if (window.confirm(`${title}\n\n${body}`)) onYes();
    return;
  }
  Alert.alert(title, body, [{ text: no, style: "cancel" }, { text: yes, style: "destructive", onPress: onYes }]);
}
